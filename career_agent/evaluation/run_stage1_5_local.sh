#!/usr/bin/env bash
set -euo pipefail

# Local-transformers eval for the standalone Stage 1.5 merged model.
# Single side only: earlier merged buckets were deleted under the
# 100 GB cap, so no paired side can mount. Optional first arg
# smoke-tests [limit] rows.
limit="${1:-}"

test -f /models/stage1-5/config.json
test -f /models/stage1-5/model.safetensors.index.json
test "$(find /models/stage1-5 -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
test -f /dataset/eval.jsonl

limit_args=()
if [[ -n "$limit" ]]; then limit_args=(--limit "$limit"); fi

python3 /inputs/eval_agent.py \
  --backend local \
  --model /models/stage1-5 \
  --eval-file /dataset/eval.jsonl \
  --output-dir /outputs/stage1-5 \
  --seeds 42 43 44 \
  --batch-size 16 \
  --max-new-tokens 1024 \
  --dtype bfloat16 \
  "${limit_args[@]}"
