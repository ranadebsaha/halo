#!/usr/bin/env bash
# One-command Stage 1.6 pipeline: split-row dataset -> private upload
# -> SFT (from public Stage 1.5) -> merge+publish to the public
# Stage 1.6 repo -> 15-row smoke eval -> printed summary.
# Paid jobs are launched detached and waited on. Run from the repo
# root inside .venv_data.
set -uo pipefail

REVISION="stage1-6-20261212-1821x229"
LOG_DIR="career_agent/.pipeline_runs/stage1-6-pipeline-$(date +%Y%m%d_%H%M%S)"
mkdir -p "$LOG_DIR"
echo "pipeline log dir: $LOG_DIR"

job_id_from() { grep -oE 'id: [0-9a-f]{20,}' | tail -1 | awk '{print $2}'; }

echo "=== PHASE 0: create public stage1-6 repo (exist_ok) ==="
python - <<'EOF' || { echo "PHASE 0 FAILED"; exit 1; }
from dotenv import load_dotenv; load_dotenv('.env')
import os
from huggingface_hub import HfApi
api = HfApi(token=os.getenv('HF_TOKEN'))
print(api.create_repo('ranadebsaha/career-agent-gemma4-stage1-6', repo_type='model', private=False, exist_ok=True))
EOF

echo "=== PHASE 1: dataset split + verify + private upload ==="
bash career_agent/pipeline/jobs/prepare_stage1_6_dataset.sh 2>&1 | tee "$LOG_DIR/phase1-dataset.log"
test "${PIPESTATUS[0]}" -eq 0 || { echo "PHASE 1 FAILED"; exit 1; }

echo "=== PHASE 2: Stage 1.6 SFT ==="
bash career_agent/pipeline/jobs/submit_stage1_6_sft.sh --dry-run --dataset-revision "$REVISION" 2>&1 | tee "$LOG_DIR/phase2-dryrun.log"
test "${PIPESTATUS[0]}" -eq 0 || { echo "PHASE 2 DRY-RUN FAILED"; exit 1; }
sft_out="$(bash career_agent/pipeline/jobs/submit_stage1_6_sft.sh --launch --dataset-revision "$REVISION" 2>&1 | tee "$LOG_DIR/phase2-launch.log")"
sft_id="$(printf '%s' "$sft_out" | job_id_from)"
test -n "$sft_id" || { echo "PHASE 2: no SFT job id parsed"; exit 1; }
echo "SFT job: $sft_id — waiting..."
hf jobs wait "ranadebsaha/$sft_id" 2>&1 | tee "$LOG_DIR/phase2-wait.log"
python - <<'EOF' || { echo "PHASE 2: adapter not found in bucket"; exit 1; }
from dotenv import load_dotenv; load_dotenv('.env')
import os
from huggingface_hub import HfApi
api = HfApi(token=os.getenv('HF_TOKEN'))
files = [f.path for f in api.list_bucket_tree('ranadebsaha/career-agent-runs', 'career-agent-gemma4-stage1-6')]
adapters = sorted(p for p in files if p.endswith('adapter_model.safetensors'))
print('adapters:', adapters)
assert adapters, files
EOF

echo "=== PHASE 3: merge + publish to public stage1-6 repo ==="
pub_out="$(bash career_agent/pipeline/jobs/submit_stage1_6_publish_api.sh --launch 2>&1 | tee "$LOG_DIR/phase3-launch.log")"
pub_id="$(printf '%s' "$pub_out" | job_id_from)"
test -n "$pub_id" || { echo "PHASE 3: no publish job id parsed"; exit 1; }
echo "publish job: $pub_id — waiting..."
hf jobs wait "ranadebsaha/$pub_id" 2>&1 | tee "$LOG_DIR/phase3-wait.log"
python - <<'EOF' || { echo "PHASE 3: public repo incomplete"; exit 1; }
from huggingface_hub import HfApi
api = HfApi()
files = api.list_repo_files('ranadebsaha/career-agent-gemma4-stage1-6', repo_type='model')
shards = [f for f in files if f.endswith('.safetensors')]
print('public repo shards:', len(shards))
assert len(shards) == 11 and 'model.safetensors.index.json' in files, files
EOF

echo "=== PHASE 4: smoke eval (15 rows x 3 seeds) ==="
eval_out="$(bash career_agent/evaluation/submit_stage1_6_local_eval.sh --launch 15 2>&1 | tee "$LOG_DIR/phase4-launch.log")"
eval_id="$(printf '%s' "$eval_out" | job_id_from)"
test -n "$eval_id" || { echo "PHASE 4: no eval job id parsed"; exit 1; }
echo "eval job: $eval_id — waiting..."
hf jobs wait "ranadebsaha/$eval_id" 2>&1 | tee "$LOG_DIR/phase4-wait.log"

mkdir -p career_agent/.pipeline_runs/stage1-6-smoke
hf buckets cp "hf://buckets/ranadebsaha/career-agent-runs/evaluations/stage1-6/stage1-6/summary.md" career_agent/.pipeline_runs/stage1-6-smoke/summary.md
test -s career_agent/.pipeline_runs/stage1-6-smoke/summary.md || { echo "PHASE 4: smoke summary missing — eval job failed, see phase4 logs"; exit 1; }
echo "=== SMOKE SUMMARY ==="
cat career_agent/.pipeline_runs/stage1-6-smoke/summary.md
echo "=== STAGE 1.6 PIPELINE DONE (log dir: $LOG_DIR) ==="
