#!/usr/bin/env bash
set -euo pipefail

usage() { echo "Usage: $0 (--dry-run|--launch)" >&2; exit 2; }
test $# -eq 1 || usage
case "$1" in --dry-run) mode=--dry-run;; --launch) mode=--detach;; *) usage;; esac

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
stamp="$(date +%Y%m%d_%H%M%S)"
bundle_rel="career_agent/.pipeline_runs/export/stage1_2_final_${stamp}"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"
cp "$repo_root/scripts/after_training/merge_peft_adapters.py" "$bundle/"
cp "$repo_root/career_agent/pipeline/jobs/run_stage1_2_export_final.sh" "$bundle/run_export_final.sh"

cd "$repo_root"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$mode" \
  --name career-gemma4-stage1-2-export-final \
  --flavor h200 \
  --timeout 120m \
  -v "$bundle_rel:/inputs:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-1-merged:/models/stage1-1:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-2:/s12:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs:/outputs:rw" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 \
  -- bash /inputs/run_export_final.sh

if [[ "$mode" == --dry-run ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 final Stage 1.2 export job submitted."
fi
