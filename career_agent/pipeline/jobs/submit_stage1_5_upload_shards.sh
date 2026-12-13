#!/usr/bin/env bash
set -euo pipefail

# Plan D submitter: chain-merge Stage 1.5 in-job and upload the three
# missing merged shards with the explicit bucket API. HF_TOKEN is read
# from the local .env, passed as an HF Jobs secret (never printed, not
# in the bundle), and used only inside the job for the upload + verify.
case "${1:---dry-run}" in
  --dry-run) mode=--dry-run ;;
  --launch) mode=--detach ;;
  *) echo "usage: bash career_agent/pipeline/jobs/submit_stage1_5_upload_shards.sh [--dry-run|--launch]" >&2; exit 2 ;;
esac
test "$#" -le 1

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
bundle_rel="career_agent/.pipeline_runs/export/stage1_5_upload_$(date +%Y%m%d_%H%M%S)"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"
cp "$repo_root/scripts/after_training/merge_peft_adapters.py" "$bundle/"
cp "$repo_root/career_agent/pipeline/jobs/run_stage1_5_upload_shards.sh" "$bundle/run_upload.sh"

token_args=()
if [[ "$mode" == "--detach" ]]; then
  hf_token_value="$(cd "$repo_root" && python -c "
from dotenv import load_dotenv; load_dotenv('.env')
import os
print(os.getenv('HF_TOKEN', ''))
")"
  test -n "$hf_token_value" || { echo "HF_TOKEN not found in .env; refusing to launch" >&2; exit 2; }
  token_args=(--secrets "HF_TOKEN=$hf_token_value")
fi

cd "$repo_root"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$mode" \
  --name career-gemma4-stage1-5-upload-shards \
  --flavor h200 \
  --timeout 120m \
  "${token_args[@]}" \
  -v "$bundle_rel:/inputs:ro" \
  -v "hf://models/ranadebsaha/career-agent-gemma4-lora:/a72:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-1-r2:/a11:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-2:/a12:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-3:/a13:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-4:/a14:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-5:/a15:ro" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 \
  -- bash /inputs/run_upload.sh

if [[ "$mode" == "--dry-run" ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 Stage 1.5 shard-upload job submitted."
fi
