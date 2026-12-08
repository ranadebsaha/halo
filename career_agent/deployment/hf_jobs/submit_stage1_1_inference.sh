#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "Usage: $0 --dry-run|--launch"
}

case "${1:-}" in
  --dry-run) run_mode=--dry-run ;;
  --launch) run_mode=--detach ;;
  *) usage; exit 2 ;;
esac

if [[ $# -ne 1 ]]; then
  usage
  exit 2
fi

if [[ "$run_mode" == "--detach" && -z "${HF_TOKEN:-}" ]]; then
  echo "HF_TOKEN is not exported; refusing to launch an authenticated endpoint." >&2
  exit 2
fi

repo_root="$(git rev-parse --show-toplevel)"
source_dir="$repo_root/career_agent/deployment/hf_jobs"
run_root="$repo_root/career_agent/.pipeline_runs/deployment"
timestamp="$(date +%Y%m%d-%H%M%S)"
bundle="$run_root/hf_stage1_1_$timestamp"

mkdir -p "$bundle"
cp "$source_dir/run_stage1_1_vllm.sh" "$bundle/"

MSYS2_ARG_CONV_EXCL='*' hf jobs run "$run_mode" \
  --name career-gemma4-stage1-1-private-inference \
  --flavor h200 \
  --timeout 2h \
  --expose 8000 \
  -v "$bundle:/inputs:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-1-merged:/models/gemma-stage1-1:ro" \
  public.ecr.aws/whitecircle/halo:vllm-0.32.0-1.3.0 -- \
  bash /inputs/run_stage1_1_vllm.sh

if [[ "$run_mode" == "--dry-run" ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 job submitted with a two-hour hard timeout."
  echo "When ready, use https://<job-id>--8000.hf.jobs/v1 as MODEL_BASE_URL."
  echo "Use career-agent-stage1-1 as MODEL_NAME and the same read-scoped HF token as MODEL_API_KEY."
fi
