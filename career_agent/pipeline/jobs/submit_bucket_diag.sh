#!/usr/bin/env bash
set -euo pipefail

# One-off diagnostic: what credentials and bucket-upload methods exist
# inside an HF Jobs container (names/signatures only, no secret values).
case "${1:---dry-run}" in
  --dry-run) mode=--dry-run ;;
  --launch) mode=--detach ;;
  *) echo "usage: bash career_agent/pipeline/jobs/submit_bucket_diag.sh [--dry-run|--launch]" >&2; exit 2 ;;
esac
test "$#" -le 1

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
bundle_rel="career_agent/.pipeline_runs/export/bucket_diag_$(date +%Y%m%d_%H%M%S)"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"
cp "$repo_root/career_agent/pipeline/jobs/run_bucket_diag.sh" "$bundle/run_diag.sh"

cd "$repo_root"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$mode" \
  --name career-bucket-diag \
  --flavor h200 \
  --timeout 30m \
  -v "$bundle_rel:/inputs:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-5-merged:/m:rw" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 \
  -- bash /inputs/run_diag.sh

if [[ "$mode" == --dry-run ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 bucket diagnostic job submitted."
fi
