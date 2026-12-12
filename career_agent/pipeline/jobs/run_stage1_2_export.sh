#!/usr/bin/env bash
set -euo pipefail

base_dir=/models/gemma-stage1-1
adapter_dir=/adapter
output_dir=/outputs/career-agent-gemma4-stage1-2-merged

test -f "$base_dir/config.json"
test -f "$base_dir/model.safetensors.index.json"
test -f "$adapter_dir/adapter_config.json"
test -f "$adapter_dir/adapter_model.safetensors"

python3 /inputs/merge_peft_adapters.py \
  --adapter_dir "$adapter_dir" \
  --output_dir "$output_dir" \
  --dtype bfloat16

# Fail loud if the merge did not produce the full standalone model.
test -f "$output_dir/model.safetensors.index.json"
test "$(find "$output_dir" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
du -sh "$output_dir"

# The bucket mount syncs ~51 GB in the background and is cut the moment this
# script exits — that is exactly how the previous attempts left only .tmp
# partials. Hold the job alive so the sync can finish. Watch from outside with
# `hf buckets ls -R <merged-path>`; Cancel only after all 11 shards plus the
# index are listed.
sleep 4500
