#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "Usage: $0 (--dry-run|--launch) --dataset-revision REVISION" >&2
  exit 2
}

mode=""
dataset_revision=""
while (($#)); do
  case "$1" in
    --dry-run|--launch)
      test -z "$mode" || usage
      mode="$1"
      ;;
    --dataset-revision)
      shift
      (($#)) || usage
      dataset_revision="$1"
      ;;
    *) usage ;;
  esac
  shift
done

test -n "$mode" || usage
test -n "$dataset_revision" || usage
[[ "$dataset_revision" != *pending* ]] || {
  echo "Refusing placeholder dataset revision: $dataset_revision" >&2
  exit 2
}

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
run_stamp="$(date +%Y%m%d_%H%M%S)"
bundle_rel="career_agent/.pipeline_runs/sft/stage1_7_${run_stamp}"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"

cp "$repo_root/career_agent/pipeline/configs/sft_gemma4_stage1_7.yaml" "$bundle/"
cp "$repo_root/career_agent/pipeline/jobs/prepare_sft_dataset.py" "$bundle/"
cp "$repo_root/career_agent/pipeline/jobs/run_stage1_7_sft.sh" "$bundle/"

job_mode=--dry-run
token_args=()
if [[ "$mode" == --launch ]]; then
  job_mode=--detach
  hf_token_value="$(cd "$repo_root" && python -c "
from dotenv import load_dotenv; load_dotenv('.env')
import os
print(os.getenv('HF_TOKEN', ''))
")"
  test -n "$hf_token_value" || { echo "HF_TOKEN not found in .env; refusing to launch" >&2; exit 2; }
  token_args=(--secrets "HF_TOKEN=$hf_token_value")
fi

cd "$repo_root"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$job_mode" \
  --name career-gemma4-stage1-7-sft \
  --flavor h200 \
  --timeout 90m \
  "${token_args[@]}" \
  -v "$bundle_rel:/inputs:ro" \
  -v "hf://models/ranadebsaha/career-agent-gemma4-stage1-6:/models/gemma-stage1-6:ro" \
  -v "hf://datasets/ranadebsaha/career-opportunity-agent-data@${dataset_revision}:/dataset:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs:/outputs:rw" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 \
  -- bash /inputs/run_stage1_7_sft.sh

if [[ "$mode" == --dry-run ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 Stage 1.7 SFT job submitted."
fi
