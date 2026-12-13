#!/usr/bin/env bash
set -euo pipefail

# Plan D: chain-merge Stage 1.5 in-job (mount sync to the bucket lost
# shards 00006/00007 and never landed copied shards), then upload the
# three missing shards with the explicit bucket API using HF_TOKEN
# passed as a job secret. The token is never printed. Upload is
# verified with an authenticated bucket listing before exit.
test -n "${HF_TOKEN:-}" || { echo "HF_TOKEN secret not present in job env"; exit 2; }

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

echo "=== uploading missing shards via bucket API ==="
python3 - <<'EOF'
import os
from huggingface_hub import HfApi

api = HfApi(token=os.environ["HF_TOKEN"])
bucket = "ranadebsaha/career-agent-runs"
prefix = "career-agent-gemma4-stage1-5-merged"
names = [
    "model-00006-of-00011.safetensors",
    "model-00007-of-00011.safetensors",
    "model-00008-of-00011.safetensors",
]
add = [(f"/tmp/chain/final/{n}", f"{prefix}/{n}") for n in names]
for local, remote in add:
    print("queue", remote, os.path.getsize(local))
api.batch_bucket_files(bucket, add=add)
print("upload call returned")

files = list(api.list_bucket_tree(bucket, prefix))
shards = sorted(f.path for f in files if f.path.endswith(".safetensors"))
print("shards in bucket now:", len(shards))
for s in shards:
    print(" ", s)
assert len(shards) == 11, shards
idx = [f.path for f in files if f.path.endswith("model.safetensors.index.json")]
assert idx, "index missing"
print("UPLOAD VERIFIED: 11/11 shards + index in bucket")
EOF

echo "=== PLAN D DONE ==="
