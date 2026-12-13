#!/usr/bin/env bash
set -euo pipefail

# Final Stage 1.4 export. The rebuilt stage1-1 base (51 GB) and the 51 GB
# output can never coexist under the 100 GB private cap, so the merge lands
# in local /tmp first. The bucket base is then deleted from OUTSIDE through
# the READY gate below, and only afterwards is the output copied over.
# Uses only the stock merge tool on a repointed adapter copy.
s11_dir=/models/stage1-3
a170_src=/s14/checkpoint-170
final_tmp=/tmp/stage1-4-merged
output_dir=/outputs/career-agent-gemma4-stage1-4-merged

echo "=== EXPORT preflight: listing mounts ==="
ls "$s11_dir" || echo "LS-MODELS-FAILED"
echo "shard count: $(find "$s11_dir" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l || true)"
ls "$a170_src" || echo "LS-S14-FAILED"
echo "=== preflight asserts ==="
test -f "$s11_dir/model.safetensors.index.json" || { echo "PREFLIGHT-FAIL: missing index"; exit 3; }
test "$(find "$s11_dir" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11 || { echo "PREFLIGHT-FAIL: shard count wrong"; exit 4; }
test -f "$a170_src/adapter_model.safetensors" || { echo "PREFLIGHT-FAIL: missing adapter"; exit 5; }
echo "=== preflight passed ==="

mkdir -p /tmp/work
cp -r "$a170_src" /tmp/work/a170
python3 - "$s11_dir" <<'EOF'
import json, sys
base, = sys.argv[1:]
path = "/tmp/work/a170/adapter_config.json"
with open(path) as fh:
    config = json.load(fh)
config["base_model_name_or_path"] = base
with open(path, "w") as fh:
    json.dump(config, fh, indent=2)
print("adapter base repointed to", base)
EOF
python3 /inputs/merge_peft_adapters.py \
  --adapter_dir /tmp/work/a170 \
  --output_dir "$final_tmp" \
  --dtype bfloat16
test -f "$final_tmp/model.safetensors.index.json"
test "$(find "$final_tmp" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
du -sh "$final_tmp"
rm -rf /tmp/work/a170

echo "MERGE COMPLETE. From OUTSIDE: delete the 11 stage1-3-merged shards plus"
echo "its index, then upload a READY sentinel into $output_dir. The job also"
echo "proceeds on its own once model-00001-of-00011.safetensors vanishes."
for _ in $(seq 1 40); do
  if [ -f "$output_dir/READY" ] || [ ! -f "$s11_dir/model-00001-of-00011.safetensors" ]; then
    break
  fi
  sleep 60
done
if [ ! -f "$output_dir/READY" ] && [ -f "$s11_dir/model-00001-of-00011.safetensors" ]; then
  echo "READY gate never opened; aborting loudly with the verified merge still in $final_tmp" >&2
  exit 1
fi
rm -f "$output_dir/READY"
rm -rf "$output_dir"
mkdir -p "$output_dir"
cp -r "$final_tmp"/. "$output_dir"/
test -f "$output_dir/model.safetensors.index.json"
test "$(find "$output_dir" -maxdepth 1 -name 'model-*.safetensors' -type f | wc -l)" -eq 11
du -sh "$output_dir"
rm -rf "$final_tmp"

# Hold the job so the ~51 GB bucket sync can land; Cancel early once all
# 11 shards plus the index are listed from outside.
sleep 1800
du -sh "$output_dir"
echo "MARKER-1729-bundle-check"
