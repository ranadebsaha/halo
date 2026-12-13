#!/usr/bin/env bash
set -euo pipefail

# Fresh-suite submitter: candidate (stage1-6) or base, same
# hand-authored 24 rows, seeds 42/43/44. Usage:
#   bash career_agent/evaluation/fresh/submit_fresh_eval.sh [--dry-run|--launch] [candidate|base]
case "${1:---dry-run}" in
  --dry-run) mode=--dry-run ;;
  --launch) mode=--detach ;;
  *) echo "usage: bash career_agent/evaluation/fresh/submit_fresh_eval.sh [--dry-run|--launch] [candidate|base]" >&2; exit 2 ;;
esac
side="${2:-candidate}"
case "$side" in
  candidate|base) ;;
  *) echo "side must be candidate or base" >&2; exit 2 ;;
esac
test "$#" -le 2

repo_root="$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)"
bundle_rel="career_agent/.pipeline_runs/evaluation/fresh_${side}_$(date +%Y%m%d_%H%M%S)"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"
cp "$repo_root/career_agent/eval_agent.py" "$bundle/"
cp "$repo_root/career_agent/evaluation/fresh/fresh_eval.jsonl" "$bundle/"
cp "$repo_root/career_agent/evaluation/fresh/run_fresh_${side}.sh" "$bundle/run_evaluation.sh"

volumes=(-v "$bundle_rel:/inputs:ro")
if [[ "$side" == candidate ]]; then
  volumes+=(-v "hf://models/ranadebsaha/career-agent-gemma4-stage1-6:/models/stage1-6:ro")
  volumes+=(-v "hf://buckets/ranadebsaha/career-agent-runs/evaluations/fresh-candidate:/outputs:rw")
else
  volumes+=(-v "hf://buckets/ranadebsaha/career-agent-runs/evaluations/fresh-base:/outputs:rw")
fi

cd "$repo_root"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$mode" \
  --name "career-gemma4-fresh-$side" \
  --flavor h200 \
  --timeout 60m \
  "${volumes[@]}" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 \
  -- bash /inputs/run_evaluation.sh

if [[ "$mode" == --dry-run ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 fresh-suite $side evaluation job submitted."
fi
