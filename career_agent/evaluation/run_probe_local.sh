#!/usr/bin/env bash
set -euo pipefail

# One-off memorization probe for the resume-diagnostic wall: the same
# stage1-3 model answers 3 TRAIN resume rows and 3 HELD-OUT resume rows,
# one greedy seed. If it asks questions on train rows but not held-out,
# the signal is a trigger/generalization problem; if it asks on neither,
# the SFT never installed the pattern at all (masking/template/capacity).
model_dir=/models/stage1-3
test -f "$model_dir/config.json"
test -f "$model_dir/model.safetensors.index.json"
test "$(find "$model_dir" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
test -f /inputs/probe.jsonl

python3 /inputs/eval_agent.py \
  --backend local \
  --model "$model_dir" \
  --eval-file /inputs/probe.jsonl \
  --output-dir /outputs/probe \
  --seeds 42 \
  --batch-size 16 \
  --max-new-tokens 1024 \
  --dtype bfloat16
