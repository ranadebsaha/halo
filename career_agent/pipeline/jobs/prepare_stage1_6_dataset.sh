#!/usr/bin/env bash
set -euo pipefail

# Stage 1.6 dataset: Halo's completion-span search only trains an
# assistant turn whose closer is an EOS id; the template's <turn|>
# closer is not one, so in a 4-message resume row only the LAST turn
# (the verdict) ever trained and turn-1 questions never got gradient
# (the 12-day 0%). Fix without touching Halo config: beside each
# original resume row, add a split row [user1 -> assistant1] where the
# questions are the last/only assistant turn and therefore train.
# Base data is the verified questions-only Stage 1.5 dataset.
REVISION="stage1-6-20261212-1821x229"
SRC="career_agent/.pipeline_runs/stage1-5-fix/dataset"
WORK="career_agent/.pipeline_runs/stage1-6-fix"
OUT="$WORK/dataset"

python - <<'EOF'
import json
from pathlib import Path
src = Path('career_agent/.pipeline_runs/stage1-5-fix/dataset/train.jsonl')
rows = [json.loads(l) for l in src.read_text(encoding='utf-8').splitlines() if l.strip()]
out = []
added = 0
for r in rows:
    out.append(r)
    if r.get('task_type') != 'resume_diagnostic':
        continue
    msgs = r['messages']
    assert [m['role'] for m in msgs] == ['user', 'assistant', 'user', 'assistant']
    split = dict(r)
    split['example_id'] = f"{r['example_id']}__q1"
    # Distinct task type: check_contamination requires resume_diagnostic
    # rows to have exactly 4 messages; the split row has 2 by design.
    # Halo SFT trains on messages only, so the label is metadata here.
    split['task_type'] = 'resume_diagnostic_q1'
    split['messages'] = [dict(msgs[0]), dict(msgs[1])]
    out.append(split)
    added += 1
assert added == 510, added
dst = Path('career_agent/.pipeline_runs/stage1-6-fix/train.jsonl')
dst.parent.mkdir(parents=True, exist_ok=True)
dst.write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in out) + '\n', encoding='utf-8')
print('split rows added:', added, 'total train:', len(out))

# Verify on disk: every split row is exactly [user, assistant] and its
# assistant turn is 3-4 numbered questions only.
check = [json.loads(l) for l in dst.read_text(encoding='utf-8').splitlines() if l.strip()]
splits = [r for r in check if str(r.get('example_id', '')).endswith('__q1')]
assert len(splits) == 510, len(splits)
import re
qpat = re.compile(r'^\s*(\d+)[.)]\s+.+\?\s*$')
for r in splits:
    assert [m['role'] for m in r['messages']] == ['user', 'assistant']
    lines = [l.strip() for l in r['messages'][1]['content'].split('\n') if l.strip()]
    assert len(lines) in (3, 4) and all(qpat.match(l) for l in lines), r['example_id']
print('verified on disk: 510 split rows, questions as only assistant turn')
EOF

mkdir -p "$OUT/rl"
cp "$WORK/train.jsonl" "$OUT/train.jsonl"
cp "$SRC/eval.jsonl" "$OUT/eval.jsonl"
cp "$SRC/rl/grpo_train.jsonl" "$OUT/rl/grpo_train.jsonl"

python - <<'EOF'
from pathlib import Path
base = Path('career_agent/.pipeline_runs/stage1-6-fix/dataset')
assert len((base/'train.jsonl').read_text(encoding='utf-8').splitlines()) == 1821
assert len((base/'eval.jsonl').read_text(encoding='utf-8').splitlines()) == 229
assert len((base/'rl/grpo_train.jsonl').read_text(encoding='utf-8').splitlines()) == 1311
print('counts ok: 1821/229/1311')
EOF

python career_agent/check_contamination.py --processed-root "$OUT"

python -m career_agent.pipeline.run upload-dataset \
  --dataset-root "$OUT" \
  --repo-id ranadebsaha/career-opportunity-agent-data \
  --revision "$REVISION" \
  --confirm-private-upload \
  --expected-train 1821 --expected-eval 229 --expected-grpo 1311

echo "Stage 1.6 dataset live at private revision $REVISION"
