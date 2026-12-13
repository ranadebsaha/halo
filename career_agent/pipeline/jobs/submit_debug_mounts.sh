#!/usr/bin/env bash
set -euo pipefail

# One-off mount diagnostic for the silent-fail export jobs. Prints what the
# container actually sees under /models/stage1-3, /s14 and /outputs.
case "${1:---dry-run}" in
  --dry-run) mode=--dry-run ;;
  --launch) mode=--detach ;;
  *) echo "usage: bash career_agent/pipeline/jobs/submit_debug_mounts.sh [--dry-run|--launch]" >&2; exit 2 ;;
esac
test "$#" -le 1

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
bundle_rel="career_agent/.pipeline_runs/export/debug_mounts_$(date +%Y%m%d_%H%M%S)"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"
cp "$repo_root/career_agent/pipeline/jobs/run_debug_mounts.sh" "$bundle/run_debug.sh"

cd "$repo_root"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$mode" \
  --name career-gemma4-debug-mounts \
  --flavor h200 \
  --timeout 30m \
  -v "$bundle_rel:/inputs:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-3-merged:/models/stage1-3:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-4:/s14:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs:/outputs:rw" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 \
  -- bash /inputs/run_debug.sh

if [[ "$mode" == --dry-run ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 debug job submitted."
fi
