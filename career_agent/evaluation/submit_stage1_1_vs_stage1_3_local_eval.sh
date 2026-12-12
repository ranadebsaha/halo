#!/usr/bin/env bash
set -euo pipefail

# Local-backend fallback submitter for the Stage 1.1 vs Stage 1.2 paired eval.
# Runs on halo:hopper-1.3.0 (proven image pull: Stage 1.2 export) with
# --backend local. Launch ONLY while the vLLM image pull is blocked by the
# ECR Public 429, one side at a time. Optional third arg smoke-tests [limit] rows.
case "${1:---dry-run}" in
  --dry-run) mode=--dry-run ;;
  --launch) mode=--detach ;;
  *) echo "usage: bash career_agent/evaluation/submit_stage1_1_vs_stage1_3_local_eval.sh [--dry-run|--launch] [--both|--stage1-1-only|--stage1-3-only] [limit]" >&2; exit 2 ;;
esac
test "$#" -le 3

side="${2:---both}"
case "$side" in
  --both|--stage1-1-only|--stage1-3-only) ;;
  *) echo "usage: bash career_agent/evaluation/submit_stage1_1_vs_stage1_3_local_eval.sh [--dry-run|--launch] [--both|--stage1-1-only|--stage1-3-only] [limit]" >&2; exit 2 ;;
esac
limit="${3:-}"

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
bundle_rel="career_agent/.pipeline_runs/evaluation/stage1_1_vs_stage1_3_local_$(date +%Y%m%d_%H%M%S)"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"
cp "$repo_root/career_agent/eval_agent.py" "$bundle/"
cp "$repo_root/career_agent/evaluation/run_stage1_1_vs_stage1_3_local.sh" "$bundle/run_evaluation.sh"

model_volumes=()
job_suffix="both"
if [[ "$side" == "--both" || "$side" == "--stage1-1-only" ]]; then
  model_volumes+=(-v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-1-merged:/models/stage1-1:ro")
fi
if [[ "$side" == "--both" || "$side" == "--stage1-3-only" ]]; then
  model_volumes+=(-v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-3-merged:/models/stage1-3:ro")
fi
if [[ "$side" != "--both" ]]; then job_suffix="${side#--}"; fi
if [[ -n "$limit" ]]; then job_suffix="$job_suffix-limit$limit"; fi

# Empty command words are rejected by HF Jobs, so the limit word is added
# only when one was actually given.
run_args=("$side")
if [[ -n "$limit" ]]; then run_args+=("$limit"); fi

cd "$repo_root"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$mode" \
  --name "career-gemma4-stage1-1-vs-stage1-3-local-$job_suffix" \
  --flavor h200 \
  --timeout 120m \
  -v "$bundle_rel:/inputs:ro" \
  -v "hf://datasets/ranadebsaha/career-opportunity-agent-data@stage1-3-20261212-1311x229:/dataset:ro" \
  "${model_volumes[@]}" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/evaluations/stage1-1-vs-stage1-3:/outputs:rw" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 \
  -- bash /inputs/run_evaluation.sh "${run_args[@]}"

if [[ "$mode" == --dry-run ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 local-backend paired evaluation job submitted."
fi
