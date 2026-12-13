#!/usr/bin/env bash
set -euo pipefail

# Publish Stage 1.5 to the PUBLIC model repo: chain-merge in-job
# (private bucket mount sync lost shards; private API upload is
# quota-blocked with 403), then upload the complete merged model to
# ranadebsaha/career-agent-gemma4-stage1-5 with the explicit Hub API
# using HF_TOKEN passed as a job secret (never printed). Verified by
# listing the repo files from inside the job before exit.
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

echo "=== uploading complete model to public repo ==="
python3 - <<'EOF'
import os
from huggingface_hub import HfApi

api = HfApi(token=os.environ["HF_TOKEN"])
repo = "ranadebsaha/career-agent-gemma4-stage1-5"
api.upload_folder(
    folder_path="/tmp/chain/final",
    repo_id=repo,
    repo_type="model",
    commit_message="Stage 1.5 merged model (questions-only resume turn-1 SFT)",
)
print("upload_folder returned")
files = api.list_repo_files(repo, repo_type="model")
shards = sorted(f for f in files if f.endswith(".safetensors"))
print("shards in repo:", len(shards))
for s in shards:
    print(" ", s)
assert len(shards) == 11, shards
assert "model.safetensors.index.json" in files
print("PUBLISH VERIFIED: 11/11 shards + index in", repo)
EOF

echo "=== PUBLISH DONE ==="
