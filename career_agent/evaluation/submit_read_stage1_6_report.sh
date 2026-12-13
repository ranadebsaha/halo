#!/usr/bin/env bash
set -euo pipefail

# Tiny read job: print the Stage 1.6 full-eval aggregate from inside
# the bucket mount (outside cp still serves the stale smoke report).
case "${1:---dry-run}" in
  --dry-run) mode=--dry-run ;;
  --launch) mode=--detach ;;
  *) echo "usage: bash career_agent/evaluation/submit_read_stage1_6_report.sh [--dry-run|--launch]" >&2; exit 2 ;;
esac
test "$#" -le 1

repo_root="$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)"
bundle_rel="career_agent/.pipeline_runs/evaluation/read_s16_$(date +%Y%m%d_%H%M%S)"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"
cp "$repo_root/career_agent/evaluation/run_read_stage1_6_report.sh" "$bundle/run_read.sh"

cd "$repo_root"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$mode" \
  --name career-read-stage1-6-report \
  --flavor h200 \
  --timeout 30m \
  -v "$bundle_rel:/inputs:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/evaluations/stage1-6:/e:ro" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 \
  -- bash /inputs/run_read.sh

if [[ "$mode" == --dry-run ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 report-read job submitted."
fi
