#!/usr/bin/env bash
set -euo pipefail

# Publish job: replay the adapter chain from the public base inside the
# job (mount sync to a private bucket folder lost shards 00006/00007),
# then copy the complete merged model into the mounted PUBLIC model
# repo folder /pub. Chain: base + ck72 + ck128 + ck82 + ck170 + ck170
# + ck166 (all adapters mounted read-only).
work=/tmp/chain
mkdir -p "$work"

echo "=== downloading public base ==="
python3 - <<'EOF'
from huggingface_hub import snapshot_download
p = snapshot_download("google/gemma-4-26B-A4B", local_dir="/tmp/chain/base0")
print("base at", p)
EOF

merge_one() {
  local base_dir="$1" adapter_src="$2" out_dir="$3" tag="$4"
  echo "=== merge $tag: $adapter_src into $base_dir ==="
  rm -rf "$work/stage_adapter"
  cp -r "$adapter_src" "$work/stage_adapter"
  python3 - "$base_dir" <<'EOF'
import json, sys
base, = sys.argv[1:]
path = "/tmp/chain/stage_adapter/adapter_config.json"
with open(path) as fh:
    config = json.load(fh)
config["base_model_name_or_path"] = base
with open(path, "w") as fh:
    json.dump(config, fh, indent=2)
print("adapter base repointed to", base)
EOF
  python3 /inputs/merge_peft_adapters.py \
    --adapter_dir "$work/stage_adapter" \
    --output_dir "$out_dir" \
    --dtype bfloat16
  test -f "$out_dir/model.safetensors.index.json"
  test "$(find "$out_dir" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
  rm -rf "$work/stage_adapter"
}

merge_one "$work/base0" /a72/checkpoint-72 "$work/m1" "stage1-ck72"
rm -rf "$work/base0"
merge_one "$work/m1" /a11/checkpoint-128 "$work/m2" "stage1.1-ck128"
rm -rf "$work/m1"
merge_one "$work/m2" /a12/checkpoint-82 "$work/m3" "stage1.2-ck82"
rm -rf "$work/m2"
merge_one "$work/m3" /a13/checkpoint-170 "$work/m4" "stage1.3-ck170"
rm -rf "$work/m3"
merge_one "$work/m4" /a14/checkpoint-170 "$work/m5" "stage1.4-ck170"
rm -rf "$work/m4"
merge_one "$work/m5" /a15/checkpoint-166 "$work/final" "stage1.5-ck166"
rm -rf "$work/m5"

echo "=== copying complete model into /pub ==="
cp -r "$work/final"/. /pub/
test -f /pub/model.safetensors.index.json
test "$(find /pub -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
du -sh /pub
echo "PUBLISH COPY COMPLETE: 11/11 shards in /pub"

# Hold so the repo sync can land before the job ends.
sleep 900
ls -la /pub
