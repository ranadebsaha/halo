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
bundle_rel="career_agent/.pipeline_runs/sft/stage1_5_${run_stamp}"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"

cp "$repo_root/career_agent/pipeline/configs/sft_gemma4_stage1_5.yaml" "$bundle/"
cp "$repo_root/career_agent/pipeline/jobs/prepare_sft_dataset.py" "$bundle/"
cp "$repo_root/career_agent/pipeline/jobs/run_stage1_5_sft.sh" "$bundle/"

job_mode=--dry-run
if [[ "$mode" == --launch ]]; then
  job_mode=--detach
fi

cd "$repo_root"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$job_mode" \
  --name career-gemma4-stage1-5-sft \
  --flavor h200 \
  --timeout 90m \
  -v "$bundle_rel:/inputs:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-4-merged:/models/gemma-stage1-4:ro" \
  -v "hf://datasets/ranadebsaha/career-opportunity-agent-data@${dataset_revision}:/dataset:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs:/outputs:rw" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 \
  -- bash /inputs/run_stage1_5_sft.sh

if [[ "$mode" == --dry-run ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 Stage 1.5 SFT job submitted."
fi
