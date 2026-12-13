#!/usr/bin/env bash
set -euo pipefail

# Baseline eval of the untrained public base model on the same
# Stage 1.6 held-out rows/seeds as the Stage 1.6 candidate, for the
# submission manifest's base-vs-trained numbers. The base downloads
# from the Hub inside the job (public; snapshot download proven).
# Optional first arg smoke-tests [limit] rows.
limit="${1:-}"

test -f /dataset/eval.jsonl

limit_args=()
if [[ -n "$limit" ]]; then limit_args=(--limit "$limit"); fi

python3 /inputs/eval_agent.py \
  --backend local \
  --model google/gemma-4-26B-A4B \
  --eval-file /dataset/eval.jsonl \
  --output-dir /outputs/base \
  --seeds 42 43 44 \
  --batch-size 16 \
  --max-new-tokens 1024 \
  --dtype bfloat16 \
  "${limit_args[@]}"

# Bucket sync of the report files has repeatedly not landed; the job
# log is the reliable channel, so print the full summary there.
echo "=== EVAL SUMMARY BEGIN ==="
cat /outputs/base/summary.md
echo "=== EVAL SUMMARY END ==="
