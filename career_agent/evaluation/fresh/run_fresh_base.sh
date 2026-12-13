#!/usr/bin/env bash
set -euo pipefail

# Fresh-suite eval of the untrained base model on the same
# hand-authored rows as the Stage 1.6 candidate fresh eval.
python3 /inputs/eval_agent.py \
  --backend local \
  --model google/gemma-4-26B-A4B \
  --eval-file /inputs/fresh_eval.jsonl \
  --output-dir /outputs/fresh-base \
  --seeds 42 43 44 \
  --batch-size 16 \
  --max-new-tokens 1024 \
  --dtype bfloat16

# Bucket sync of report files has repeatedly not landed; the job log
# is the reliable channel, so print the full summary there.
echo "=== EVAL SUMMARY BEGIN ==="
cat /outputs/fresh-base/summary.md
echo "=== EVAL SUMMARY END ==="
