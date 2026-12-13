# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: ft-gemma
- Model: google/gemma-4-26B-A4B
- Category (optimization tracks): none, this is a post-training track
- Reference row (optimization tracks): none
- Best-use tracks: baseten, nebius, openrouter, white-circle, firecrawl
- Team lead: @ranadebsaha
- Branch of the public fork that holds the final code: work

## What changed and why

I post-trained `google/gemma-4-26B-A4B` with Halo SFT on a readiness-first career workflow: given a profile, a
target role and supplied source context, the model asks three or four numbered scenario questions before any
verdict, then gives an evidence-based verdict, the smallest material skill gaps, and a plan whose every job,
resource and event is quoted from that context. Two data-side changes carry the result, and neither touches Halo
code or a config key. Stage 1.6 fixed a multi-turn masking boundary: with `train_on_completions_only` an assistant
turn trains only when its span ends at an EOS id, the template closes a turn with `<turn|>`, and a Halo-saved
checkpoint records `eos_token_id: 1`, so every non-final assistant turn was a no-op span and the questions never
received gradient; the fix adds a train-only split row `[user -> questions]` per resume conversation, so the
questions become the only assistant turn the span rule trains. Stage 1.7 is a conversational-robustness patch on
that model's public merge: 380 locally built rows restate a sampled row's opening in natural student phrasing over
the same context and the same target, so the task mode survives how people actually write.

## Result

Percentages over the same 229 held-out rows and seeds 42, 43 and 44, one generation per row per seed, so 687
generations per side, 0 failed rows on either side. Baseline is the untrained base model (job
6b1e21aa83f78225c4a21898), value is Stage 1.7 (job 6b1e5a77cc12545d65665b53); local Transformers backend,
bfloat16, greedy decoding, 16 conversations per batch, 1 x H200.

| Metric | Base model | Stage 1.7 |
|---|---|---|
| url_citation_grounding_rate | 80.95% | 99.64% |
| url_hallucination_rate | 19.05% | 0.36% |
| url_grounding_row_accuracy | 94.32% | 99.56% |
| video_index_grounding_rate | 100.00% | 98.65% |
| video_index_row_accuracy | 90.39% | 98.69% |
| resume_diagnostic_accuracy | 1.08% | 93.55% |
| calendar_schema_accuracy | 0.00% | 94.44% |
| email_triage_schema_accuracy | 0.00% | 88.89% |
| selection_draft_separation | 0.00% | 83.33% |

The manifest's headline pair is `url_citation_grounding_rate`: 80.95% without the change, 99.64% with it. Lower is
better only for `url_hallucination_rate`, and one point moves the wrong way: `video_index_grounding_rate` falls
from 100.00% to 98.65%. Greedy decoding makes the three seeds repeat runs of the same prompts, so `repeats: 3`
measures run-to-run stability.

A separate fresh suite of 24 hand-authored rows, outside both training and the held-out split, gives resume
91.67%, calendar 100.00%, email 66.67% and selection 0.00% (seeds 42, 43, 44; job 6b1e5a8383f78225c4a24443). Where
it disagrees with the held-out split, the fresh figure is the honest one for unseen shapes.

## How to reproduce

```bash
python -c "from huggingface_hub import hf_hub_download; hf_hub_download(repo_id='ranadebsaha/career-opportunity-agent-data', repo_type='dataset', filename='eval.jsonl', revision='stage1-7-20261213-2201x229', local_dir='/tmp/career-agent-data')" && python career_agent/eval_agent.py --backend local --model ranadebsaha/career-agent-gemma4-stage1-7 \
  --eval-file /tmp/career-agent-data/eval.jsonl --seeds 42 43 44 --batch-size 16 --max-new-tokens 1024 --dtype bfloat16 \
  --output-dir /tmp/career-agent-eval
```

`eval.jsonl` is the 229-row held-out file of `ranadebsaha/career-opportunity-agent-data`, revision
`stage1-7-20261213-2201x229`, fetched from the public Hub revision by the first half of the command (no token needed); `--model google/gemma-4-26B-A4B` gives the baseline column. One H200, and
`run.minutes` 45 is one model over the three seeds, so the two columns are two runs of that command. Training is
`bash career_agent/pipeline/jobs/submit_stage1_7_sft.sh --launch --dataset-revision
stage1-7-20261213-2201x229` with `career_agent/pipeline/configs/sft_gemma4_stage1_7.yaml`.

## What it builds on

Nothing that `builds_on` lists. The base model is used as published, the framework is Halo at `base_commit`, the
conversations were generated from public job, course, event and video sources, and the final stage starts from my
own published Stage 1.6 merge.

## Limits

- Selection/draft separation is the weak point: 83.33% held-out but 0.00% on fresh items, where the model falls
  into another task mode on newly written celebration shapes.
- Email triage is 88.89% held-out and 66.67% fresh; calendar schema 94.44% held-out and 100.00% fresh.
- `video_index_grounding_rate` regresses from 100.00% to 98.65%.
- Fresh-suite coverage is three tasks on 24 rows with no paired base run; elsewhere, and for general
  instruction-following regressions, generalisation is unmeasured.
- Summaries live in the Hugging Face Job logs, not report files, because the storage mount dropped the report
  overwrites; the job IDs above are the record.
- One model family, one language mix, one workflow: nothing here covers other career tasks or serving cost.

## Acknowledgment

- Rules read and accepted by: @ranadebsaha, 2026-12-04
