#!/usr/bin/env bash
# Mount diagnostic for the silent-fail export jobs. No `set -e` on purpose:
# every check must print, nothing may exit silently.
echo "=== DEBUG mounts ==="
echo "--- /models/stage1-3 (expect 11 shards + index + configs) ---"
ls /models/stage1-3/ 2>&1 | head -30 || echo "LS-MODELS-FAILED"
echo "--- model shard count (expect 11) ---"
find /models/stage1-3 -maxdepth 1 -name 'model-*.safetensors' -type f 2>&1 | wc -l
echo "--- /s14/checkpoint-170 (expect adapter files) ---"
ls /s14/checkpoint-170/ 2>&1 || echo "LS-S14-FAILED"
echo "--- /outputs writability ---"
mkdir -p /outputs/career-agent-gemma4-stage1-4-merged
touch /outputs/career-agent-gemma4-stage1-4-merged/.writetest 2>&1 && echo "OUTPUTS-WRITABLE" || echo "OUTPUTS-NOT-WRITABLE"
echo "=== DEBUG DONE ==="
