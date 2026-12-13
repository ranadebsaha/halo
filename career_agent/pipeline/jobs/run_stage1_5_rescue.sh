#!/usr/bin/env bash
set -euo pipefail

# Plan B rescue: three Stage 1.5 shards never renamed out of bucket sync
# staging (.tmp* files inside the merged folder). Each tmp is identified
# by its safetensors header tensor set against the index weight_map,
# its byte length is checked against the header data offsets, and only
# then is it renamed in place on the mount.
python3 - <<'EOF'
import json, os, struct

root = "/m"
with open(os.path.join(root, "model.safetensors.index.json")) as fh:
    index = json.load(fh)
weight_map = index["weight_map"]

expected = {}
for tensor, shard in weight_map.items():
    expected.setdefault(shard, set()).add(tensor)

missing = [s for s in sorted(expected) if not os.path.exists(os.path.join(root, s))]
print("missing shards:", missing)

tmps = sorted(f for f in os.listdir(root) if f.startswith(".tmp"))
print("tmp files:", tmps)

for tmp in tmps:
    path = os.path.join(root, tmp)
    with open(path, "rb") as fh:
        raw = fh.read(8)
        if len(raw) < 8:
            print(tmp, "too short, skipping")
            continue
        (hlen,) = struct.unpack("<Q", raw)
        header = json.loads(fh.read(hlen))
    tensors = {k for k in header if k != "__metadata__"}
    data_end = max(header[k]["data_offsets"][1] for k in tensors)
    expected_size = 8 + hlen + data_end
    actual_size = os.path.getsize(path)
    match = [s for s in missing if expected[s] == tensors]
    all_match = [s for s in expected if expected[s] == tensors]
    print(tmp, "size", actual_size, "header-implied", expected_size, "missing-match", match, "any-match", all_match)
    if not match and not all_match:
        for s in missing:
            print("  vs", s, "common", len(expected[s] & tensors),
                  "tmp-only", sorted(tensors - expected[s])[:5],
                  "shard-only", sorted(expected[s] - tensors)[:5])
    if actual_size != expected_size:
        print(tmp, "SIZE MISMATCH — not copying")
        continue
    if len(match) != 1:
        print(tmp, "no unique missing-shard match — not copying")
        continue
    target = os.path.join(root, match[0])
    # The bucket mount refuses rename; copy in place instead and leave
    # the tmp for outside cleanup.
    import shutil
    shutil.copyfile(path, target)
    assert os.path.getsize(target) == actual_size
    missing.remove(match[0])
    print("copied", tmp, "->", match[0])

print("still missing:", missing)
shards = [f for f in os.listdir(root) if f.startswith("model-") and f.endswith(".safetensors")]
print("shards now:", len(shards))
assert not missing and len(shards) == 11, "rescue incomplete"
print("RESCUE COMPLETE: 11/11 shards present")
EOF

# Brief hold so the rename sync can land before the job ends.
sleep 120
ls -la /m
