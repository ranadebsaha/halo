#!/usr/bin/env bash
set -euo pipefail

# One side per job keeps each launch identical in shape to the proven
# single-model evals (Stage 1 vs Stage 1.1, Stage 1.1 vs GRPO smoke):
# one full 11-shard model mount, same seeds and generation settings.
side="${1:---both}"
case "$side" in
  --both|--stage1-1-only|--stage1-2-only) ;;
  *) echo "usage: bash run_stage1_1_vs_stage1_2.sh [--both|--stage1-1-only|--stage1-2-only]" >&2; exit 2 ;;
esac

run_side() {
  local name="$1"
  local model_dir="/models/$name"
  test -f "$model_dir/config.json"
  test -f "$model_dir/model.safetensors.index.json"
  test "$(find "$model_dir" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
  test -f /dataset/eval.jsonl

  python3 /inputs/eval_agent.py \
    --backend vllm \
    --model "$model_dir" \
    --eval-file /dataset/eval.jsonl \
    --output-dir "/outputs/$name" \
    --seeds 42 43 44 \
    --batch-size 16 \
    --max-new-tokens 1024 \
    --tensor-parallel-size 1 \
    --dtype bfloat16
}

case "$side" in
  --both) run_side stage1-1; run_side stage1-2 ;;
  --stage1-1-only) run_side stage1-1 ;;
  --stage1-2-only) run_side stage1-2 ;;
esac
