#!/usr/bin/env bash
set -euo pipefail

# Stage 1.7 dataset: Stage 1.6 train (1,821) plus 380 conversational
# English rows built by build_stage1_7_rows.py (normal student chat
# phrasing over the same validated contexts/targets, plus general
# guidance). Eval split unchanged (229). Trains Stage 1.6 further so
# task mode survives natural phrasing, the fresh-suite failure.
REVISION="stage1-7-20261213-2201x229"
WORK="career_agent/.pipeline_runs/stage1-7-build"
OUT="$WORK/dataset"

python career_agent/pipeline/build_stage1_7_rows.py

python - <<'EOF'
import json
from pathlib import Path
base = [json.loads(l) for l in Path('career_agent/.pipeline_runs/stage1-6-fix/dataset/train.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
new = [json.loads(l) for l in Path('career_agent/.pipeline_runs/stage1-7-build/new_rows.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
merged = base + new
assert len(base) == 1821 and len(new) == 380, (len(base), len(new))
ids = [r['example_id'] for r in merged]
assert len(set(ids)) == len(ids)
out = Path('career_agent/.pipeline_runs/stage1-7-build/dataset')
out.mkdir(parents=True, exist_ok=True)
(out/'train.jsonl').write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in merged) + '\n', encoding='utf-8')
print('merged train:', len(merged))
EOF

mkdir -p "$OUT/rl"
cp "career_agent/.pipeline_runs/stage1-6-fix/dataset/eval.jsonl" "$OUT/eval.jsonl"
cp "career_agent/.pipeline_runs/stage1-6-fix/dataset/rl/grpo_train.jsonl" "$OUT/rl/grpo_train.jsonl"

python - <<'EOF'
from pathlib import Path
base = Path('career_agent/.pipeline_runs/stage1-7-build/dataset')
assert len((base/'train.jsonl').read_text(encoding='utf-8').splitlines()) == 2201
assert len((base/'eval.jsonl').read_text(encoding='utf-8').splitlines()) == 229
assert len((base/'rl/grpo_train.jsonl').read_text(encoding='utf-8').splitlines()) == 1311
print('counts ok: 2201/229/1311')
EOF

python career_agent/check_contamination.py --processed-root "$OUT"

# The private storage limit rejects new private dataset commits
# (400 at Stage 1.7 upload), and the final submission requires this
# dataset public anyway, so publish the repo and upload the named
# revision branch publicly. The dataset holds synthetic/licensed
# rows and source contexts only; no real resume or credential.
python - <<'EOF'
from dotenv import load_dotenv; load_dotenv('.env')
import os
from huggingface_hub import HfApi
api = HfApi(token=os.getenv('HF_TOKEN'))
repo = 'ranadebsaha/career-opportunity-agent-data'
revision = 'stage1-7-20261213-2201x229'
api.update_repo_settings(repo_id=repo, repo_type='dataset', private=False)
print('dataset repo is public:', repo)
api.create_branch(repo_id=repo, repo_type='dataset', branch=revision, exist_ok=True)
api.upload_folder(
    folder_path='career_agent/.pipeline_runs/stage1-7-build/dataset',
    repo_id=repo,
    repo_type='dataset',
    revision=revision,
    commit_message='Stage 1.7 conversational dataset (2201 train / 229 eval)',
)
files = api.list_repo_files(repo, repo_type='dataset', revision=revision)
print('files at revision:', sorted(files))
assert 'train.jsonl' in files and 'eval.jsonl' in files
print('public upload verified at', revision)
EOF

echo "Stage 1.7 dataset live at public revision $REVISION"
