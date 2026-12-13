#!/usr/bin/env bash
set -euo pipefail

# Fresh-suite eval of the Stage 1.6 candidate on hand-authored rows
# that are in neither the train split nor the held-out eval split.
python3 /inputs/eval_agent.py \
  --backend local \
  --model /models/stage1-6 \
  --eval-file /inputs/fresh_eval.jsonl \
  --output-dir /outputs/fresh-candidate \
  --seeds 42 43 44 \
  --batch-size 16 \
  --max-new-tokens 1024 \
  --dtype bfloat16

# Bucket sync of report files has repeatedly not landed; the job log
# is the reliable channel, so print the full summary there.
echo "=== EVAL SUMMARY BEGIN ==="
cat /outputs/fresh-candidate/summary.md
echo "=== EVAL SUMMARY END ==="
