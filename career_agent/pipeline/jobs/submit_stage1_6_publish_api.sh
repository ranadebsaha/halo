#!/usr/bin/env bash
set -euo pipefail

# Publish Stage 1.6 to ranadebsaha/career-agent-gemma4-stage1-6.
# The target repo must already exist and be public. HF_TOKEN comes
# from the local .env as an HF Jobs secret (never printed/bundled).
case "${1:---dry-run}" in
  --dry-run) mode=--dry-run ;;
  --launch) mode=--detach ;;
  *) echo "usage: bash career_agent/pipeline/jobs/submit_stage1_6_publish_api.sh [--dry-run|--launch]" >&2; exit 2 ;;
esac
test "$#" -le 1

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
bundle_rel="career_agent/.pipeline_runs/export/stage1_6_publish_$(date +%Y%m%d_%H%M%S)"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"
cp "$repo_root/scripts/after_training/merge_peft_adapters.py" "$bundle/"
cp "$repo_root/career_agent/pipeline/jobs/run_stage1_6_publish_api.sh" "$bundle/run_publish.sh"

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
  --name career-gemma4-stage1-6-publish-api \
  --flavor h200 \
  --timeout 120m \
  "${token_args[@]}" \
  -v "$bundle_rel:/inputs:ro" \
  -v "hf://models/ranadebsaha/career-agent-gemma4-stage1-5:/models/gemma-stage1-5:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-6:/a16:ro" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 \
  -- bash /inputs/run_publish.sh

if [[ "$mode" == "--dry-run" ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 Stage 1.6 publish job submitted."
fi
