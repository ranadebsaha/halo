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

if [[ "$run_mode" == "--detach" && -z "${WHITECIRCLE_API_KEY:-}" ]]; then
  echo "WHITECIRCLE_API_KEY is not exported; refusing to launch." >&2
  exit 2
fi

repo_root="$(git rev-parse --show-toplevel)"
source_dir="$repo_root/career_agent/pipeline/grpo"
run_root="$repo_root/career_agent/.pipeline_runs/grpo"
timestamp="$(date +%Y%m%d-%H%M%S)"
bundle="$run_root/$timestamp"
network_group="career-gemma4-grpo-$timestamp"

mkdir -p "$bundle"
cp "$source_dir/run_vllm_stage1_1.sh" "$bundle/"
cp "$source_dir/run_trainer_stage1_1.sh" "$bundle/"
cp "$repo_root/career_agent/configs/grpo_gemma4.yaml" "$bundle/"

common=(
  --flavor h200
  --network-group "$network_group"
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-1-merged:/models/gemma-stage1-1:ro"
  -v "$bundle:/inputs:ro"
)

echo "Previewing/submitting vLLM server in network group: $network_group"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$run_mode" \
  --name career-gemma4-stage1-1-grpo-vllm \
  --timeout 45m \
  --network-alias vllm \
  "${common[@]}" \
  public.ecr.aws/whitecircle/halo:vllm-0.32.0-1.3.0 -- \
  bash /inputs/run_vllm_stage1_1.sh

trainer_secret=()
if [[ "$run_mode" == "--detach" ]]; then
  trainer_secret=(--secrets WHITECIRCLE_API_KEY)
fi

echo "Previewing/submitting trainer in network group: $network_group"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$run_mode" \
  --name career-gemma4-stage1-1-grpo-trainer \
  --timeout 30m \
  --network-alias trainer \
  "${trainer_secret[@]}" \
  "${common[@]}" \
  -v "hf://datasets/ranadebsaha/career-opportunity-agent-data@stage1-1-20261206-960x160:/dataset:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs:/outputs:rw" \
  -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 -- \
  bash /inputs/run_trainer_stage1_1.sh

if [[ "$run_mode" == "--dry-run" ]]; then
  echo "Dry run complete. No jobs were submitted."
else
  echo "Both paid H200 jobs were submitted. Monitor them with: hf jobs ps"
fi
