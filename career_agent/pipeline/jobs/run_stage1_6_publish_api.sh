#!/usr/bin/env bash
set -euo pipefail

# Publish Stage 1.6: merge the Stage 1.6 adapter (highest checkpoint-*
# in /a16) into the mounted public Stage 1.5 model, then upload the
# complete model to the public repo ranadebsaha/career-agent-gemma4-
# stage1-6 with the explicit Hub API (HF_TOKEN as a job secret, never
# printed). Verified by listing repo files before exit.
test -n "${HF_TOKEN:-}" || { echo "HF_TOKEN secret not present in job env"; exit 2; }

base_dir=/models/gemma-stage1-5
final_tmp=/tmp/stage1-6-merged

a_src="$(ls -d /a16/checkpoint-* 2>/dev/null | sort -t- -k2 -n | tail -1)"
test -n "$a_src"
echo "adapter source: $a_src"
test -f "$base_dir/model.safetensors.index.json"
test "$(find "$base_dir" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
test -f "$a_src/adapter_model.safetensors"

mkdir -p /tmp/work
cp -r "$a_src" /tmp/work/adapter
python3 - "$base_dir" <<'EOF'
import json, sys
base, = sys.argv[1:]
path = "/tmp/work/adapter/adapter_config.json"
with open(path) as fh:
    config = json.load(fh)
config["base_model_name_or_path"] = base
with open(path, "w") as fh:
    json.dump(config, fh, indent=2)
print("adapter base repointed to", base)
EOF
python3 /inputs/merge_peft_adapters.py \
  --adapter_dir /tmp/work/adapter \
  --output_dir "$final_tmp" \
  --dtype bfloat16
test -f "$final_tmp/model.safetensors.index.json"
test "$(find "$final_tmp" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
rm -rf /tmp/work/adapter

echo "=== uploading complete model to public repo stage1-6 ==="
python3 - <<'EOF'
import os
from huggingface_hub import HfApi

api = HfApi(token=os.environ["HF_TOKEN"])
repo = "ranadebsaha/career-agent-gemma4-stage1-6"
api.upload_folder(
    folder_path="/tmp/stage1-6-merged",
    repo_id=repo,
    repo_type="model",
    commit_message="Stage 1.6 merged model (resume turn-1 split-row fix)",
)
print("upload_folder returned")
files = api.list_repo_files(repo, repo_type="model")
shards = sorted(f for f in files if f.endswith(".safetensors"))
print("shards in repo:", len(shards))
assert len(shards) == 11, shards
assert "model.safetensors.index.json" in files
print("PUBLISH VERIFIED: 11/11 shards + index in", repo)
EOF

echo "=== PUBLISH DONE ==="
