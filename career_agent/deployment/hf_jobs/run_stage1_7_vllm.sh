#!/usr/bin/env bash
set -euo pipefail

model_dir=/models/gemma-stage1-7

test -f "$model_dir/config.json"
test -f "$model_dir/model.safetensors.index.json"
shard_count="$(find "$model_dir" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)"
test "$shard_count" -eq 11
echo "Verified standalone Stage 1.7 export: $shard_count shards"

exec vllm serve "$model_dir" \
  --host 0.0.0.0 \
  --port 8000 \
  --served-model-name career-agent-stage1-7 \
  --tensor-parallel-size 1 \
  --gpu-memory-utilization 0.85 \
  --dtype auto \
  --max-model-len 9216 \
  --moe-backend triton \
  --enable-prefix-caching
