#!/usr/bin/env bash
set -euo pipefail

MODEL_DIR=/models/gemma-stage1-1
OUTPUT_DIR=/outputs/career-agent-gemma4-stage1-1-grpo-smoke15

test -f "$MODEL_DIR/config.json"
test -f /dataset/rl/grpo_train.jsonl
test -n "${HF_NETWORK_GROUP_PREFIX:-}"

export VLLM_GROUP_HOST="${HF_NETWORK_GROUP_PREFIX}trainer"

exec python scripts/training/grpo/online.py /inputs/grpo_gemma4.yaml \
  --model_name_or_path="$MODEL_DIR" \
  --vllm_server_host="${HF_NETWORK_GROUP_PREFIX}vllm" \
  --vllm_server_port=8000 \
  --output_dir="$OUTPUT_DIR" \
  --report_to=none
