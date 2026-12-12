#!/usr/bin/env bash
set -euo pipefail

# Local-transformers fallback for the Stage 1.1 vs Stage 1.2 paired eval.
# Same rows, seeds and generation settings as run_stage1_1_vs_stage1_2.sh,
# but --backend local so it runs on halo:hopper-1.3.0, whose image pull is
# proven on HF Jobs (Stage 1.2 export). Use only while the vLLM image pull
# is blocked by the ECR Public 429; the paired comparison stays fair because
# both sides use the same backend. Optional second arg smoke-tests [limit] rows.
side="${1:---both}"
limit="${2:-}"
case "$side" in
  --both|--stage1-1-only|--stage1-2-only) ;;
  *) echo "usage: bash run_stage1_1_vs_stage1_2_local.sh [--both|--stage1-1-only|--stage1-2-only] [limit]" >&2; exit 2 ;;
esac

run_side() {
  local name="$1"
  local model_dir="/models/$name"
  test -f "$model_dir/config.json"
  test -f "$model_dir/model.safetensors.index.json"
  test "$(find "$model_dir" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
  test -f /dataset/eval.jsonl

  limit_args=()
  if [[ -n "$limit" ]]; then limit_args=(--limit "$limit"); fi

  python3 /inputs/eval_agent.py \
    --backend local \
    --model "$model_dir" \
    --eval-file /dataset/eval.jsonl \
    --output-dir "/outputs/$name" \
    --seeds 42 43 44 \
    --batch-size 16 \
    --max-new-tokens 1024 \
    --dtype bfloat16 \
    "${limit_args[@]}"
}

case "$side" in
  --both) run_side stage1-1; run_side stage1-2 ;;
  --stage1-1-only) run_side stage1-1 ;;
  --stage1-2-only) run_side stage1-2 ;;
esac
