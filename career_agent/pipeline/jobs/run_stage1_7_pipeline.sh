#!/usr/bin/env bash
# One-command Stage 1.7 pipeline: conversational dataset -> private
# upload -> SFT (from public Stage 1.6) -> merge+publish to the
# public Stage 1.7 repo -> 15-row smoke eval. The acceptance gate is
# NOT this smoke: Stage 1.7 replaces Stage 1.6 as candidate only if
# the full held-out eval plus the fresh suite (run afterwards) show
# no material regression. Paid jobs are launched detached and
# waited on. Run from the repo root inside .venv_data.
set -uo pipefail

REVISION="stage1-7-20261213-2201x229"
LOG_DIR="career_agent/.pipeline_runs/stage1-7-pipeline-$(date +%Y%m%d_%H%M%S)"
mkdir -p "$LOG_DIR"
echo "pipeline log dir: $LOG_DIR"

job_id_from() { grep -oE 'id: [0-9a-f]{20,}' | tail -1 | awk '{print $2}'; }

echo "=== PHASE 0: create public stage1-7 repo (exist_ok) ==="
python - <<'EOF' || { echo "PHASE 0 FAILED"; exit 1; }
from dotenv import load_dotenv; load_dotenv('.env')
import os
from huggingface_hub import HfApi
api = HfApi(token=os.getenv('HF_TOKEN'))
print(api.create_repo('ranadebsaha/career-agent-gemma4-stage1-7', repo_type='model', private=False, exist_ok=True))
EOF

echo "=== PHASE 1: conversational dataset + verify + private upload ==="
bash career_agent/pipeline/jobs/prepare_stage1_7_dataset.sh 2>&1 | tee "$LOG_DIR/phase1-dataset.log"
test "${PIPESTATUS[0]}" -eq 0 || { echo "PHASE 1 FAILED"; exit 1; }

echo "=== PHASE 2: Stage 1.7 SFT ==="
bash career_agent/pipeline/jobs/submit_stage1_7_sft.sh --dry-run --dataset-revision "$REVISION" 2>&1 | tee "$LOG_DIR/phase2-dryrun.log"
test "${PIPESTATUS[0]}" -eq 0 || { echo "PHASE 2 DRY-RUN FAILED"; exit 1; }
sft_out="$(bash career_agent/pipeline/jobs/submit_stage1_7_sft.sh --launch --dataset-revision "$REVISION" 2>&1 | tee "$LOG_DIR/phase2-launch.log")"
sft_id="$(printf '%s' "$sft_out" | job_id_from)"
test -n "$sft_id" || { echo "PHASE 2: no SFT job id parsed"; exit 1; }
echo "SFT job: $sft_id — waiting..."
hf jobs wait "ranadebsaha/$sft_id" 2>&1 | tee "$LOG_DIR/phase2-wait.log"
# hf jobs wait can drop its connection mid-run; poll the bucket for
# the final adapter instead of trusting the wait alone.
python - <<'EOF' || { echo "PHASE 2: adapter not found in public repo — check the SFT job log before continuing"; exit 1; }
from dotenv import load_dotenv; load_dotenv('.env')
import os, time
from huggingface_hub import HfApi
api = HfApi(token=os.getenv('HF_TOKEN'))
ok = False
for _ in range(60):
    files = api.list_repo_files('ranadebsaha/career-agent-gemma4-stage1-7', repo_type='model')
    print('repo adapter present:', 'adapter/adapter_model.safetensors' in files)
    if 'adapter/adapter_model.safetensors' in files:
        ok = True
        break
    time.sleep(30)
assert ok
EOF

echo "=== PHASE 3: merge + publish to public stage1-7 repo ==="
pub_out="$(bash career_agent/pipeline/jobs/submit_stage1_7_publish_api.sh --launch 2>&1 | tee "$LOG_DIR/phase3-launch.log")"
pub_id="$(printf '%s' "$pub_out" | job_id_from)"
test -n "$pub_id" || { echo "PHASE 3: no publish job id parsed"; exit 1; }
echo "publish job: $pub_id — waiting..."
hf jobs wait "ranadebsaha/$pub_id" 2>&1 | tee "$LOG_DIR/phase3-wait.log"
python - <<'EOF' || { echo "PHASE 3: public repo incomplete"; exit 1; }
from huggingface_hub import HfApi
api = HfApi()
files = api.list_repo_files('ranadebsaha/career-agent-gemma4-stage1-7', repo_type='model')
shards = [f for f in files if f.endswith('.safetensors')]
print('public repo shards:', len(shards))
assert len(shards) == 11 and 'model.safetensors.index.json' in files, files
EOF

echo "=== PHASE 4: smoke eval (15 rows x 3 seeds) ==="
eval_out="$(bash career_agent/evaluation/submit_stage1_7_local_eval.sh --launch 15 2>&1 | tee "$LOG_DIR/phase4-launch.log")"
eval_id="$(printf '%s' "$eval_out" | job_id_from)"
test -n "$eval_id" || { echo "PHASE 4: no eval job id parsed"; exit 1; }
echo "eval job: $eval_id — waiting..."
hf jobs wait "ranadebsaha/$eval_id" 2>&1 | tee "$LOG_DIR/phase4-wait.log"

echo "=== STAGE 1.7 PIPELINE DONE (log dir: $LOG_DIR) ==="
echo "Next gates: full held-out eval (submit_stage1_7_local_eval.sh --launch)"
echo "and fresh suite (evaluation/fresh/submit_fresh_stage1_7.sh --launch)."
