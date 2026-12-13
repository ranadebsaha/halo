#!/usr/bin/env bash
# One-command Stage 1.5 pipeline: fixed questions-only dataset -> private
# upload -> SFT (from Stage 1.4 merged) -> lossless export (with the
# outside gate delete of the Stage 1.4 shards) -> 15-row smoke eval.
# Every paid job is launched detached and waited on; the smoke summary
# is printed at the end. Run from the repo root inside .venv_data.
set -uo pipefail

REVISION="stage1-5-20261212-1311x229"
LOG_DIR="career_agent/.pipeline_runs/stage1-5-pipeline-$(date +%Y%m%d_%H%M%S)"
mkdir -p "$LOG_DIR"
echo "pipeline log dir: $LOG_DIR"

job_id_from() { grep -oE 'id: [0-9a-f]{20,}' | tail -1 | awk '{print $2}'; }

echo "=== PHASE 1: dataset fix + verify + private upload ==="
bash career_agent/pipeline/jobs/prepare_stage1_5_dataset.sh 2>&1 | tee "$LOG_DIR/phase1-dataset.log"
test "${PIPESTATUS[0]}" -eq 0 || { echo "PHASE 1 FAILED"; exit 1; }

echo "=== PHASE 2: Stage 1.5 SFT ==="
bash career_agent/pipeline/jobs/submit_stage1_5_sft.sh --dry-run --dataset-revision "$REVISION" 2>&1 | tee "$LOG_DIR/phase2-dryrun.log"
test "${PIPESTATUS[0]}" -eq 0 || { echo "PHASE 2 DRY-RUN FAILED"; exit 1; }
sft_out="$(bash career_agent/pipeline/jobs/submit_stage1_5_sft.sh --launch --dataset-revision "$REVISION" 2>&1 | tee "$LOG_DIR/phase2-launch.log")"
sft_id="$(printf '%s' "$sft_out" | job_id_from)"
test -n "$sft_id" || { echo "PHASE 2: no SFT job id parsed"; exit 1; }
echo "SFT job: $sft_id — waiting (up to 90m)..."
hf jobs wait "ranadebsaha/$sft_id" 2>&1 | tee "$LOG_DIR/phase2-wait.log"

python - <<'EOF' || { echo "PHASE 2: adapter not found in bucket"; exit 1; }
from dotenv import load_dotenv; load_dotenv('.env')
import os
from huggingface_hub import HfApi
api = HfApi(token=os.getenv('HF_TOKEN'))
files = [f.path for f in api.list_bucket_tree('ranadebsaha/career-agent-runs', 'career-agent-gemma4-stage1-5')]
adapters = sorted(p for p in files if p.endswith('adapter_model.safetensors'))
print('adapters:', adapters)
assert adapters, files
EOF

echo "=== PHASE 3: Stage 1.5 export ==="
bash career_agent/pipeline/jobs/submit_stage1_5_export_final.sh --dry-run 2>&1 | tee "$LOG_DIR/phase3-dryrun.log"
test "${PIPESTATUS[0]}" -eq 0 || { echo "PHASE 3 DRY-RUN FAILED"; exit 1; }
exp_out="$(bash career_agent/pipeline/jobs/submit_stage1_5_export_final.sh --launch 2>&1 | tee "$LOG_DIR/phase3-launch.log")"
exp_id="$(printf '%s' "$exp_out" | job_id_from)"
test -n "$exp_id" || { echo "PHASE 3: no export job id parsed"; exit 1; }
echo "export job: $exp_id — waiting for MERGE COMPLETE..."
merged=0
for i in $(seq 1 45); do
  if hf jobs logs "ranadebsaha/$exp_id" 2>/dev/null | grep -q "MERGE COMPLETE"; then merged=1; break; fi
  sleep 60
done
test "$merged" -eq 1 || { echo "PHASE 3: MERGE COMPLETE not seen in 45m"; exit 1; }
echo "merge complete — deleting the 11 stage1-4 shards + index (gate)..."
for i in $(seq 1 11); do
  f=$(printf "model-%05d-of-00011.safetensors" "$i")
  yes | hf buckets remove "ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-4-merged/$f" || { echo "gate delete failed on $f"; exit 1; }
done
yes | hf buckets remove "ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-4-merged/model.safetensors.index.json" || { echo "gate delete failed on index"; exit 1; }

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
test "$ok" -eq 1 || { echo "PHASE 3: stage1-5-merged sync incomplete"; exit 1; }
hf jobs cancel "ranadebsaha/$exp_id" || true
echo "export verified; export job cancelled to stop the sync-hold billing."

echo "=== PHASE 4: smoke eval (15 rows x 3 seeds) ==="
eval_out="$(bash career_agent/evaluation/submit_stage1_5_local_eval.sh --launch 15 2>&1 | tee "$LOG_DIR/phase4-launch.log")"
eval_id="$(printf '%s' "$eval_out" | job_id_from)"
test -n "$eval_id" || { echo "PHASE 4: no eval job id parsed"; exit 1; }
echo "eval job: $eval_id — waiting..."
hf jobs wait "ranadebsaha/$eval_id" 2>&1 | tee "$LOG_DIR/phase4-wait.log"

mkdir -p career_agent/.pipeline_runs/stage1-5-smoke
hf buckets cp "hf://buckets/ranadebsaha/career-agent-runs/evaluations/stage1-5/stage1-5/summary.md" career_agent/.pipeline_runs/stage1-5-smoke/summary.md
echo "=== SMOKE SUMMARY ==="
cat career_agent/.pipeline_runs/stage1-5-smoke/summary.md
echo "=== PIPELINE DONE (log dir: $LOG_DIR) ==="
