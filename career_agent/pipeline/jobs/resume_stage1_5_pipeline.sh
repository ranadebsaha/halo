#!/usr/bin/env bash
# Resume after the Stage 1.5 pipeline's merge-poll stalled (hf jobs logs
# crashes on Windows with a charmap codec error on Bangla log lines, so
# the poller never saw MERGE COMPLETE). Assumes the gate delete of the
# stage1-4 shards is already done and the export job is copying.
# Waits for the stage1-5-merged bucket sync, cancels the export job,
# then runs the 15-row smoke eval and prints its summary.
set -uo pipefail

EXP_ID="6b1d5349cc12545d6565a50c"

echo "waiting for stage1-5-merged to sync (11 shards + index)..."
ok=0
for i in $(seq 1 60); do
  cnt="$(python - <<'EOF'
from dotenv import load_dotenv; load_dotenv('.env')
import os
from huggingface_hub import HfApi
api = HfApi(token=os.getenv('HF_TOKEN'))
files = list(api.list_bucket_tree('ranadebsaha/career-agent-runs', 'career-agent-gemma4-stage1-5-merged'))
s = sum(1 for f in files if f.path.endswith('.safetensors'))
x = sum(1 for f in files if f.path.endswith('model.safetensors.index.json'))
print(f"{s} {x}")
EOF
)"
  echo "sync check: shards/index = $cnt"
  if [[ "$cnt" == "11 1" ]]; then ok=1; break; fi
  sleep 60
done
test "$ok" -eq 1 || { echo "stage1-5-merged sync incomplete"; exit 1; }
hf jobs cancel "ranadebsaha/$EXP_ID" || true
echo "export verified; export job cancelled to stop the sync-hold billing."

echo "=== smoke eval (15 rows x 3 seeds) ==="
job_id_from() { grep -oE 'id: [0-9a-f]{20,}' | tail -1 | awk '{print $2}'; }
eval_out="$(bash career_agent/evaluation/submit_stage1_5_local_eval.sh --launch 15 2>&1)"
printf '%s\n' "$eval_out"
eval_id="$(printf '%s' "$eval_out" | job_id_from)"
test -n "$eval_id" || { echo "no eval job id parsed"; exit 1; }
echo "eval job: $eval_id — waiting..."
hf jobs wait "ranadebsaha/$eval_id"

mkdir -p career_agent/.pipeline_runs/stage1-5-smoke
hf buckets cp "hf://buckets/ranadebsaha/career-agent-runs/evaluations/stage1-5/stage1-5/summary.md" career_agent/.pipeline_runs/stage1-5-smoke/summary.md
echo "=== SMOKE SUMMARY ==="
cat career_agent/.pipeline_runs/stage1-5-smoke/summary.md
echo "=== RESUME PIPELINE DONE ==="
