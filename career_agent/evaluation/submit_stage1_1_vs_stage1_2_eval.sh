#!/usr/bin/env bash
set -euo pipefail

case "${1:---dry-run}" in
  --dry-run) mode=--dry-run ;;
  --launch) mode=--detach ;;
  *) echo "usage: bash career_agent/evaluation/submit_stage1_1_vs_stage1_2_eval.sh [--dry-run|--launch] [--both|--stage1-1-only|--stage1-2-only]" >&2; exit 2 ;;
esac
test "$#" -le 2

# Split sides into one single-model job each: the only spec that has ever
# succeeded in this account mounts one full model (Stage 1 vs Stage 1.1 and
# Stage 1.1 vs GRPO smoke both ran that shape). It also halves the work under
# the 60-minute timeout on the larger 214-row held-out split.
side="${2:---both}"
case "$side" in
  --both|--stage1-1-only|--stage1-2-only) ;;
  *) echo "usage: bash career_agent/evaluation/submit_stage1_1_vs_stage1_2_eval.sh [--dry-run|--launch] [--both|--stage1-1-only|--stage1-2-only]" >&2; exit 2 ;;
esac

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
bundle_rel="career_agent/.pipeline_runs/evaluation/stage1_1_vs_stage1_2_$(date +%Y%m%d_%H%M%S)"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"
cp "$repo_root/career_agent/eval_agent.py" "$bundle/"
cp "$repo_root/career_agent/evaluation/run_stage1_1_vs_stage1_2.sh" "$bundle/run_evaluation.sh"

model_volumes=()
job_suffix="both"
if [[ "$side" == "--both" || "$side" == "--stage1-1-only" ]]; then
  model_volumes+=(-v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-1-merged:/models/stage1-1:ro")
fi
if [[ "$side" == "--both" || "$side" == "--stage1-2-only" ]]; then
  model_volumes+=(-v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-2-merged:/models/stage1-2:ro")
fi
if [[ "$side" != "--both" ]]; then job_suffix="${side#--}"; fi

cd "$repo_root"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$mode" \
  --name "career-gemma4-stage1-1-vs-stage1-2-eval-$job_suffix" \
  --flavor h200 \
  --timeout 60m \
  -v "$bundle_rel:/inputs:ro" \
  -v "hf://datasets/ranadebsaha/career-opportunity-agent-data@stage1-2-20261208-1266x214:/dataset:ro" \
  "${model_volumes[@]}" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/evaluations/stage1-1-vs-stage1-2:/outputs:rw" \
  public.ecr.aws/whitecircle/halo:vllm-0.32.0 \
  -- bash /inputs/run_evaluation.sh "$side"

if [[ "$mode" == --dry-run ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 paired evaluation job submitted."
fi
