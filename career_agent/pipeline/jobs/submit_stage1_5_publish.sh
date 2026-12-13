#!/usr/bin/env bash
set -euo pipefail

# Publish submitter: chain-merge Stage 1.5 in-job and copy the complete
# model into the mounted public model repo (see run_stage1_5_publish.sh).
# The target repo must already exist (created publicly beforehand).
case "${1:---dry-run}" in
  --dry-run) mode=--dry-run ;;
  --launch) mode=--detach ;;
  *) echo "usage: bash career_agent/pipeline/jobs/submit_stage1_5_publish.sh [--dry-run|--launch]" >&2; exit 2 ;;
esac
test "$#" -le 1

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
bundle_rel="career_agent/.pipeline_runs/export/stage1_5_publish_$(date +%Y%m%d_%H%M%S)"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"
cp "$repo_root/scripts/after_training/merge_peft_adapters.py" "$bundle/"
cp "$repo_root/career_agent/pipeline/jobs/run_stage1_5_publish.sh" "$bundle/run_publish.sh"

cd "$repo_root"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$mode" \
  --name career-gemma4-stage1-5-publish \
  --flavor h200 \
  --timeout 120m \
  -v "$bundle_rel:/inputs:ro" \
  -v "hf://models/ranadebsaha/career-agent-gemma4-lora:/a72:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-1-r2:/a11:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-2:/a12:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-3:/a13:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-4:/a14:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-5:/a15:ro" \
  -v "hf://models/ranadebsaha/career-agent-gemma4-stage1-5:/pub:rw" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 \
  -- bash /inputs/run_publish.sh

if [[ "$mode" == --dry-run ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 Stage 1.5 publish job submitted."
fi
