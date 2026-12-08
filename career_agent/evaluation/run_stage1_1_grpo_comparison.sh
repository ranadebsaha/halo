#!/usr/bin/env bash
set -euo pipefail

MODEL_DIR=/models/gemma-stage1-1
ADAPTER_DIR=/models/grpo-checkpoint-15

test -f "$MODEL_DIR/config.json"
test -f "$MODEL_DIR/model.safetensors.index.json"
test "$(find "$MODEL_DIR" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
test -f "$ADAPTER_DIR/adapter_config.json"
test -f "$ADAPTER_DIR/adapter_model.safetensors"

python3 /inputs/eval_agent.py \
  --backend vllm \
  --model "$MODEL_DIR" \
  --eval-file /inputs/eval.jsonl \
  --output-dir /outputs/stage1-1 \
  --seeds 42 43 44 \
  --batch-size 16 \
  --max-new-tokens 1024 \
  --tensor-parallel-size 1 \
  --dtype bfloat16

python3 /inputs/eval_agent.py \
  --backend vllm \
  --model "$MODEL_DIR" \
  --adapter "$ADAPTER_DIR" \
  --eval-file /inputs/eval.jsonl \
  --output-dir /outputs/stage1-1-grpo-smoke15 \
  --seeds 42 43 44 \
  --batch-size 16 \
  --max-new-tokens 1024 \
  --tensor-parallel-size 1 \
  --vllm-max-lora-rank 32 \
  --dtype bfloat16
