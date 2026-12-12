#!/usr/bin/env bash
set -euo pipefail

# Rebuild the standalone Stage 1.1 model with no 51 GB base in the bucket:
# merge checkpoint-72 over the public Hub base into local /tmp, then merge
# checkpoint-128 over that local merge straight into the bucket.
# Peak local ~51 GB, peak bucket ~58 GB. Uses only the stock merge tool;
# the second adapter copy is repointed at its staged base so no recorded
# ephemeral path is ever read.
lora_dir=/lora/checkpoint-72
a128_src=/r2/checkpoint-128
expected_base=google/gemma-4-26B-A4B
s1_dir=/tmp/stage1-merge
output_dir=/outputs/career-agent-gemma4-stage1-1-merged

test -f "$lora_dir/adapter_model.safetensors"
test -f "$a128_src/adapter_model.safetensors"

mkdir -p /tmp/work
cp -r "$lora_dir" /tmp/work/a72
python3 - "$expected_base" <<'EOF'
import json, sys
expected, = sys.argv[1:]
path = "/tmp/work/a72/adapter_config.json"
with open(path) as fh:
    config = json.load(fh)
actual = config.get("base_model_name_or_path")
if actual != expected:
    sys.exit(f"REFUSING: checkpoint-72 names base {actual!r}, expected {expected!r}")
print("checkpoint-72 base confirmed:", actual)
EOF
python3 /inputs/merge_peft_adapters.py \
  --adapter_dir /tmp/work/a72 \
  --output_dir "$s1_dir" \
  --dtype bfloat16
test -f "$s1_dir/model.safetensors.index.json"
test "$(find "$s1_dir" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
rm -rf /tmp/work/a72

cp -r "$a128_src" /tmp/work/a128
python3 - "$s1_dir" <<'EOF'
import json, sys
base, = sys.argv[1:]
path = "/tmp/work/a128/adapter_config.json"
with open(path) as fh:
    config = json.load(fh)
config["base_model_name_or_path"] = base
with open(path, "w") as fh:
    json.dump(config, fh, indent=2)
print("adapter base repointed to", base)
EOF
python3 /inputs/merge_peft_adapters.py \
  --adapter_dir /tmp/work/a128 \
  --output_dir "$output_dir" \
  --dtype bfloat16
test -f "$output_dir/model.safetensors.index.json"
test "$(find "$output_dir" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
du -sh "$output_dir"
rm -rf /tmp/work/a128 "$s1_dir"

# Hold the job so the ~51 GB bucket sync can land; Cancel early once all
# 11 shards plus the index are listed from outside.
sleep 2700
