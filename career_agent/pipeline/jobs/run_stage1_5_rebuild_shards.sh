#!/usr/bin/env bash
set -euo pipefail

# Plan C: rebuild the two lost Stage 1.5 shards (00006, 00007) by
# replaying the full adapter chain from the public base, then copy
# only the missing shards into the Stage 1.5 merged bucket folder.
# Chain (PROJECT_SPEC): base + ck72 (model repo) + ck128 (stage1-1-r2)
# + ck82 (stage1-2) + ck170 (stage1-3) + ck170 (stage1-4) + ck166
# (stage1-5). Intermediates live in /tmp and are deleted as we go.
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

echo "=== copying missing shards into /m ==="
python3 - <<'EOF'
import os, shutil
src = "/tmp/chain/final"
dst = "/m"
for name in ("model-00006-of-00011.safetensors", "model-00007-of-00011.safetensors", "model-00008-of-00011.safetensors"):
    target = os.path.join(dst, name)
    if os.path.exists(target):
        print("already present, skipping", name)
        continue
    source = os.path.join(src, name)
    shutil.copyfile(source, target)
    assert os.path.getsize(target) == os.path.getsize(source)
    print("copied", name, os.path.getsize(target))
shards = [f for f in os.listdir(dst) if f.startswith("model-") and f.endswith(".safetensors")]
print("shards in /m now:", len(shards))
assert len(shards) == 11, shards
print("REBUILD COMPLETE: 11/11 shards present")
EOF

# Hold so the copied shards' bucket sync can land before the job ends.
sleep 600
ls -la /m
