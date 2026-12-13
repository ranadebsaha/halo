#!/usr/bin/env bash
# Read the Stage 1.6 full-eval aggregate through the bucket mount
# (the outside listing/cp still serves the earlier smoke report).
python3 - <<'EOF'
import json
p = "/e/stage1-6/report.json"
with open(p, encoding="utf-8") as fh:
    r = json.load(fh)
print("rows_per_seed:", r["rows_per_seed"])
for k, v in r["aggregate"].items():
    print(k, v)
EOF
echo "=== READ DONE ==="
