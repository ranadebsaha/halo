#!/usr/bin/env bash
set -euo pipefail

# Fresh-suite eval of the Stage 1.7 candidate on the same
# hand-authored 24 rows used for the Stage 1.6 fresh runs.
python3 /inputs/eval_agent.py \
  --backend local \
  --model /models/stage1-7 \
  --eval-file /inputs/fresh_eval.jsonl \
  --output-dir /outputs/fresh-stage1-7 \
  --seeds 42 43 44 \
  --batch-size 16 \
  --max-new-tokens 1024 \
  --dtype bfloat16

echo "=== EVAL SUMMARY BEGIN ==="
cat /outputs/fresh-stage1-7/summary.md
echo "=== EVAL SUMMARY END ==="
