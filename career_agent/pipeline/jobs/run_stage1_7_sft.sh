#!/usr/bin/env bash
set -euo pipefail

model_dir=/models/gemma-stage1-6
dataset_dir=/tmp/career-agent-stage1-7-dataset

test -f "$model_dir/config.json"
test -f "$model_dir/model.safetensors.index.json"
shard_count="$(find "$model_dir" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)"
test "$shard_count" -eq 11

python3 /inputs/prepare_sft_dataset.py \
  --train /dataset/train.jsonl \
  --test /dataset/eval.jsonl \
  --output "$dataset_dir" \
  --expected-train 2201 \
  --expected-test 229

halo launch sft /inputs/sft_gemma4_stage1_7.yaml -n 1 --report_to=none

# The private runs bucket is at its storage limit and its mount
# fails checkpoint saves with I/O errors, so training wrote to the
# job's local /tmp. Upload only the final adapter (no optimizer
# state) to the public Stage 1.7 model repo with the explicit Hub
# API; the publish job merges from there.
test -n "${HF_TOKEN:-}" || { echo "HF_TOKEN secret not present in job env"; exit 2; }
final_ckpt="$(ls -d /tmp/career-agent-gemma4-stage1-7/checkpoint-* | sort -t- -k2 -n | tail -1)"
echo "final checkpoint: $final_ckpt"
test -f "$final_ckpt/adapter_model.safetensors"
python3 - "$final_ckpt" <<'EOF'
import os, sys
from huggingface_hub import HfApi
api = HfApi(token=os.environ["HF_TOKEN"])
repo = "ranadebsaha/career-agent-gemma4-stage1-7"
api.upload_file(
    path_or_fileobj=os.path.join(sys.argv[1], "adapter_model.safetensors"),
    path_in_repo="adapter/adapter_model.safetensors",
    repo_id=repo,
    repo_type="model",
    commit_message="Stage 1.7 final LoRA adapter weights",
)
api.upload_file(
    path_or_fileobj=os.path.join(sys.argv[1], "adapter_config.json"),
    path_in_repo="adapter/adapter_config.json",
    repo_id=repo,
    repo_type="model",
    commit_message="Stage 1.7 final LoRA adapter config",
)
files = api.list_repo_files(repo, repo_type="model")
print("repo files:", sorted(files))
assert "adapter/adapter_model.safetensors" in files
print("ADAPTER UPLOAD VERIFIED in", repo)
EOF
