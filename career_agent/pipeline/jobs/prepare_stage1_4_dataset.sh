#!/usr/bin/env bash
set -euo pipefail

# Stage 1.4 dataset: the verdict-first wall survived 510 question-first
# turn-1s (Stage 1.3 smoke 0.00%; probe 0.00% even on TRAIN rows), so every
# resume turn-1 is rewritten to QUESTIONS ONLY — no analysis preamble for
# the model to hide behind. Same 1311/229/1311 shape, same IDs, same eval
# split and GRPO prompts (prompts are user-only and unchanged). Local work
# plus private upload only; no training, merge, or publication.
REVISION="stage1-4-20261212-1311x229"
BASE="career_agent/.pipeline_runs/prepare-dataset-20261212T061146Z/dataset"
WORK="career_agent/.pipeline_runs/stage1-4-fix"
OUT="$WORK/dataset"

python - <<'EOF'
import json, re
from pathlib import Path
qpat = re.compile(r'^\s*(\d+)[.)]\s+.+\?\s*$')
src = Path('career_agent/.pipeline_runs/prepare-dataset-20261212T061146Z/dataset/train.jsonl')
rows = [json.loads(l) for l in src.read_text(encoding='utf-8').splitlines() if l.strip()]
out = []
fixed = 0
for r in rows:
    if r.get('task_type') != 'resume_diagnostic':
        out.append(r)
        continue
    msgs = [dict(m) for m in r['messages']]
    t1 = next(m for m in msgs if m['role'] == 'assistant')
    lines = [l.strip() for l in t1['content'].split('\n') if qpat.match(l.strip())]
    assert len(lines) in (3, 4), (r.get('example_id'), len(lines))
    assert [qpat.match(l).group(1) for l in lines] == [str(i) for i in range(1, len(lines) + 1)]
    assert sum(l.count('?') for l in lines) == len(lines)
    t1['content'] = '\n'.join(lines)
    out.append(r)
    fixed += 1
assert fixed == sum(1 for r in rows if r.get('task_type') == 'resume_diagnostic') == 510, fixed
Path('career_agent/.pipeline_runs/stage1-4-fix/train.jsonl').write_text(
    '\n'.join(json.dumps(r, ensure_ascii=False) for r in out) + '\n', encoding='utf-8')
print('resume rewritten:', fixed)
EOF

mkdir -p "$OUT/rl"
cp "$WORK/train.jsonl" "$OUT/train.jsonl"
cp "$BASE/eval.jsonl" "$OUT/eval.jsonl"
cp "$BASE/rl/grpo_train.jsonl" "$OUT/rl/grpo_train.jsonl"

python - <<'EOF'
import json
from pathlib import Path
base = Path('career_agent/.pipeline_runs/stage1-4-fix/dataset')
train = (base/'train.jsonl').read_text(encoding='utf-8').splitlines()
ev = (base/'eval.jsonl').read_text(encoding='utf-8').splitlines()
grpo = (base/'rl/grpo_train.jsonl').read_text(encoding='utf-8').splitlines()
assert len(train) == 1311, len(train)
assert len(ev) == 229, len(ev)
assert len(grpo) == 1311, len(grpo)
print('counts ok: 1311/229/1311')
EOF

python career_agent/check_contamination.py --processed-root "$OUT"

python -m career_agent.pipeline.run upload-dataset \
  --dataset-root "$OUT" \
  --repo-id ranadebsaha/career-opportunity-agent-data \
  --revision "$REVISION" \
  --confirm-private-upload \
  --expected-train 1311 --expected-eval 229 --expected-grpo 1311

echo "Stage 1.4 dataset live at private revision $REVISION"
