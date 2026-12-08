#!/usr/bin/env bash
set -euo pipefail

MODEL_DIR=/models/gemma-stage1-1

test -f "$MODEL_DIR/config.json"
test -f "$MODEL_DIR/model.safetensors.index.json"
test "$(find "$MODEL_DIR" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11

exec vllm serve "$MODEL_DIR" \
  --host 0.0.0.0 \
  --port 8000 \
  --tensor-parallel-size 1 \
  --gpu-memory-utilization 0.85 \
  --dtype auto \
  --max-model-len 9216 \
  --weight-transfer-config '{"backend":"nccl"}' \
  --moe-backend triton \
  --return-tokens-as-token-ids \
  --logprobs-mode processed_logprobs \
  --enable-prefix-caching
