#!/usr/bin/env bash
set -euo pipefail

model_dir=/models/gemma-stage1-4
dataset_dir=/tmp/career-agent-stage1-5-dataset

test -f "$model_dir/config.json"
test -f "$model_dir/model.safetensors.index.json"
shard_count="$(find "$model_dir" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)"
test "$shard_count" -eq 11

python3 /inputs/prepare_sft_dataset.py \
  --train /dataset/train.jsonl \
  --test /dataset/eval.jsonl \
  --output "$dataset_dir" \
  --expected-train 1311 \
  --expected-test 229

halo launch sft /inputs/sft_gemma4_stage1_5.yaml -n 1 --report_to=none
