#!/usr/bin/env bash
set -euo pipefail

# Local-transformers eval for the public Stage 1.7 merged model on
# the unchanged 229-row held-out split. Optional first arg smoke-tests
# [limit] rows.
limit="${1:-}"

test -f /models/stage1-7/config.json
test -f /models/stage1-7/model.safetensors.index.json
test "$(find /models/stage1-7 -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
test -f /dataset/eval.jsonl

limit_args=()
if [[ -n "$limit" ]]; then limit_args=(--limit "$limit"); fi

python3 /inputs/eval_agent.py \
  --backend local \
  --model /models/stage1-7 \
  --eval-file /dataset/eval.jsonl \
  --output-dir /outputs/stage1-7 \
  --seeds 42 43 44 \
  --batch-size 16 \
  --max-new-tokens 1024 \
  --dtype bfloat16 \
  "${limit_args[@]}"

# Bucket sync of the report files has repeatedly not landed; the job
# log is the reliable channel, so print the full summary there.
echo "=== EVAL SUMMARY BEGIN ==="
cat /outputs/stage1-7/summary.md
echo "=== EVAL SUMMARY END ==="
