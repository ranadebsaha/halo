#!/usr/bin/env bash
set -euo pipefail

# Local-backend submitter for the Stage 1.5 single-side eval on
# halo:hopper-1.3.0 (proven image pull). Optional second arg
# smoke-tests [limit] rows.
case "${1:---dry-run}" in
  --dry-run) mode=--dry-run ;;
  --launch) mode=--detach ;;
  *) echo "usage: bash career_agent/evaluation/submit_stage1_5_local_eval.sh [--dry-run|--launch] [limit]" >&2; exit 2 ;;
esac
test "$#" -le 2
limit="${2:-}"

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
bundle_rel="career_agent/.pipeline_runs/evaluation/stage1_5_local_$(date +%Y%m%d_%H%M%S)"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"
cp "$repo_root/career_agent/eval_agent.py" "$bundle/"
cp "$repo_root/career_agent/evaluation/run_stage1_5_local.sh" "$bundle/run_evaluation.sh"

job_suffix="full"
if [[ -n "$limit" ]]; then job_suffix="limit$limit"; fi
run_args=()
if [[ -n "$limit" ]]; then run_args+=("$limit"); fi

cd "$repo_root"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$mode" \
  --name "career-gemma4-stage1-5-local-$job_suffix" \
  --flavor h200 \
  --timeout 120m \
  -v "$bundle_rel:/inputs:ro" \
  -v "hf://models/ranadebsaha/career-agent-gemma4-stage1-5:/models/stage1-5:ro" \
  -v "hf://datasets/ranadebsaha/career-opportunity-agent-data@stage1-5-20261212-1311x229:/dataset:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/evaluations/stage1-5:/outputs:rw" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 \
  -- bash /inputs/run_evaluation.sh "${run_args[@]}"

if [[ "$mode" == --dry-run ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 local-backend Stage 1.5 evaluation job submitted."
fi
