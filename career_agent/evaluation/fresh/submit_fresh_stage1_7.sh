#!/usr/bin/env bash
set -euo pipefail

# Fresh-suite submitter for the Stage 1.7 model. Usage:
#   bash career_agent/evaluation/fresh/submit_fresh_stage1_7.sh [--dry-run|--launch]
case "${1:---dry-run}" in
  --dry-run) mode=--dry-run ;;
  --launch) mode=--detach ;;
  *) echo "usage: bash career_agent/evaluation/fresh/submit_fresh_stage1_7.sh [--dry-run|--launch]" >&2; exit 2 ;;
esac
test "$#" -le 1

repo_root="$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)"
bundle_rel="career_agent/.pipeline_runs/evaluation/fresh_stage1_7_$(date +%Y%m%d_%H%M%S)"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"
cp "$repo_root/career_agent/eval_agent.py" "$bundle/"
cp "$repo_root/career_agent/evaluation/fresh/fresh_eval.jsonl" "$bundle/"
cp "$repo_root/career_agent/evaluation/fresh/run_fresh_stage1_7.sh" "$bundle/run_evaluation.sh"

cd "$repo_root"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$mode" \
  --name career-gemma4-fresh-stage1-7 \
  --flavor h200 \
  --timeout 60m \
  -v "$bundle_rel:/inputs:ro" \
  -v "hf://models/ranadebsaha/career-agent-gemma4-stage1-7:/models/stage1-7:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/evaluations/fresh-stage1-7:/outputs:rw" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 \
  -- bash /inputs/run_evaluation.sh

if [[ "$mode" == --dry-run ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 fresh-suite Stage 1.7 evaluation job submitted."
fi
