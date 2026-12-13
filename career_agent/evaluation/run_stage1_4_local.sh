#!/usr/bin/env bash
set -euo pipefail

# Local-transformers eval for the standalone Stage 1.4 merged model.
# Single side only: the stage1-1 and stage1-3 merged buckets were deleted
# under the 100 GB cap, so no paired side can mount. Compares against the
# recorded Stage 1.1 214-row local-backend reference in the roadmap, with
# the 229-row dataset difference noted as a limitation. Optional first
# arg smoke-tests [limit] rows.
limit="${1:-}"

test -f /models/stage1-4/config.json
test -f /models/stage1-4/model.safetensors.index.json
test "$(find /models/stage1-4 -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
test -f /dataset/eval.jsonl

limit_args=()
if [[ -n "$limit" ]]; then limit_args=(--limit "$limit"); fi

python3 /inputs/eval_agent.py \
  --backend local \
  --model /models/stage1-4 \
  --eval-file /dataset/eval.jsonl \
  --output-dir /outputs/stage1-4 \
  --seeds 42 43 44 \
  --batch-size 16 \
  --max-new-tokens 1024 \
  --dtype bfloat16 \
  "${limit_args[@]}"
