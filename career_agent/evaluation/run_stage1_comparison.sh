#!/usr/bin/env bash
set -euo pipefail

side="${1:---both}"
case "$side" in
  --stage1-only|--both) ;;
  *) echo "usage: bash run_stage1_comparison.sh [--stage1-only|--both]" >&2; exit 2 ;;
esac

test -f /models/gemma-stage1-1/config.json
test -f /models/gemma-stage1-1/model.safetensors.index.json

shard_count="$(find /models/gemma-stage1-1 -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)"
test "$shard_count" -eq 11
echo "Verified Stage 1.1 export: $shard_count shards"

python3 /inputs/eval_agent.py \
  --backend vllm \
  --model google/gemma-4-26B-A4B \
  --adapter /models/stage1 \
  --eval-file /inputs/eval.jsonl \
  --output-dir /outputs/stage1 \
  --seeds 42 43 44 \
  --batch-size 16 \
  --max-new-tokens 1024 \
  --tensor-parallel-size 1 \
  --vllm-max-lora-rank 32 \
  --dtype bfloat16

if [[ "$side" == "--both" ]]; then
  python3 /inputs/eval_agent.py \
    --backend vllm \
    --model /models/gemma-stage1-1 \
    --eval-file /inputs/eval.jsonl \
    --output-dir /outputs/stage1-1 \
    --seeds 42 43 44 \
    --batch-size 16 \
    --max-new-tokens 1024 \
    --tensor-parallel-size 1 \
    --dtype bfloat16
fi
