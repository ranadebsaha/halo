#!/usr/bin/env bash
set -euo pipefail

mode="${1:---dry-run}"
case "$mode" in
  --dry-run) submit_flag=(--dry-run) ;;
  --launch) submit_flag=(--detach) ;;
  *) echo "usage: bash career_agent/evaluation/submit_hf_job.sh [--dry-run|--launch]" >&2; exit 2 ;;
esac

side="${2:---both}"
case "$side" in
  --stage1-only|--both) ;;
  *) echo "usage: bash career_agent/evaluation/submit_hf_job.sh [--dry-run|--launch] [--stage1-only|--both]" >&2; exit 2 ;;
esac

test -f career_agent/eval_agent.py
test -f career_agent/data/processed/eval.jsonl

bundle_root="career_agent/.pipeline_runs/evaluation"
mkdir -p "$bundle_root"
bundle="$bundle_root/hf_eval_bundle_$(date +%Y%m%d_%H%M%S)"
mkdir "$bundle"
cp career_agent/eval_agent.py "$bundle/eval_agent.py"
cp career_agent/data/processed/eval.jsonl "$bundle/eval.jsonl"
cp career_agent/evaluation/run_stage1_comparison.sh "$bundle/run_evaluation.sh"

MSYS2_ARG_CONV_EXCL='*' hf jobs run "${submit_flag[@]}" \
  --name career-gemma4-stage1-vs-stage1-1-eval \
  --flavor h200 \
  --timeout 45m \
  -v "$bundle:/inputs:ro" \
  -v hf://models/ranadebsaha/career-agent-gemma4-lora/checkpoint-72:/models/stage1:ro \
  -v hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-1-merged:/models/gemma-stage1-1:ro \
  -v hf://buckets/ranadebsaha/career-agent-runs/evaluations/stage1-vs-stage1-1:/outputs:rw \
  public.ecr.aws/whitecircle/halo:vllm-0.32.0 \
  -- bash /inputs/run_evaluation.sh "$side"
