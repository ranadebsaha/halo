# Draft: dataset card for `ranadebsaha/career-opportunity-agent-data`

Unpublished card text for the Hugging Face dataset repository. Revision `stage1-7-20261213-2201x229`, the one the
competition submission pins, is published; this card text has not been written to the Hub yet.

---

```yaml
---
license: other
language:
  - en
  - hi
  - bn
  - mr
  - or
task_categories:
  - text-generation
tags:
  - white-circle-halo-competition
  - career
  - synthetic
  - grounded-generation
---
```

# career-opportunity-agent-data

This dataset was built for the **White Circle Halo Competition** (post-training track `ft-gemma`) and is
submitted to it. It trains a readiness-first career agent on `google/gemma-4-26B-A4B` with Halo.

The licence is not settled yet: the generated conversations are the team's own work, while the source pages they
quote keep their own terms. Choose the licence before publishing the card and state it here and in the front
matter; do not leave the field as `other` without a reason.

## Revision this card describes

`stage1-7-20261213-2201x229`

| File | Rows | What it holds |
|---|---|---|
| `train.jsonl` | 2201 | SFT conversations in `messages` form, including the Stage 1.6 split rows and the Stage 1.7 conversational rows |
| `eval.jsonl` | 229 | held-out SFT conversations; unchanged since Stage 1.6 and untouched by the later rewrites; the evaluation set of the submission |
| `rl/grpo_train.jsonl` | 1311 | prompt-only rows (`example_id`, `task_type`, `prompt`): system and user turns only, no assistant target |

Earlier revisions of this repository (`960x160`, `1266x214`, `1311x229`, `1821x229`) are the earlier stages of the
same series. Every revision is immutable: a new stage writes a new revision name, never an in-place edit.

## Row format

An SFT row carries `example_id`, `task_type` and `messages`, a list of `{"role", "content"}` turns. A
`resume_diagnostic` row is exactly four turns, `user → assistant → user → assistant`, and the first assistant turn
ends with three or four numbered scenario questions, one per line, before any verdict. A Stage 1.6 split row has
`task_type: resume_diagnostic_q1`, two turns `user → assistant`, and holds the same candidate turn and the same
questions as its parent row, so the questions become the last and only assistant turn. A Stage 1.7 conversational
row keeps its source row's context and assistant target and changes only the user's opening.

Task types: `resume_diagnostic`, `resume_diagnostic_q1`, `learning_event_roadmap`, `calendar_event`,
`email_triage`, `dsa_practice_plan`, `resume_portfolio`, `interview_mock`, `outreach_template`, `crash_prep`, and
the selection/offer post task. Structured tasks answer with a single strict JSON object; the calendar object has
exactly `title`, `start`, `end`, `location`, `reminder_minutes`, `url`, `notes`, and the mail object has exactly
`status`, `evidence`, `prep_48_hours`, `learning_urls`.

## How it was built

1. **Collection.** Public job, course (NPTEL/SWAYAM), video-playlist, event and practice-platform pages were found
   with a search API and read for provenance; job-board reposts and aggregators were rejected as evidence. Each
   retained source keeps its canonical URL, title and the text a row may cite.
2. **Generation.** Baseten (`Qwen/Qwen2.5-72B-Instruct`), Nebius Token Factory
   (`meta-llama/Llama-3.3-70B-Instruct`) and OpenRouter (`deepseek/deepseek-chat`) wrote each conversation from one
   row's own source block, in English with a minority of Bangla, Hindi, Hinglish, Marathi and Odia examples. JSON
   keys, source titles and URLs stay verbatim.
3. **Validation.** A row is kept only if its assistant turns cite nothing outside its own source block, its schema
   is valid, its diagnostic question contract holds, and it is neither an exact nor a near duplicate of another
   row. Validation rejects invented NPTEL week or module numbers, secondary registration links, and unsolicited
   cloud or AWS links.
4. **Splitting.** Each source category is split 85/15 with no URL or title overlap between train and evaluation,
   and the held-out rows are pinned by count, not re-split at training time.
5. **Local derivations, no provider call.** Two groups in this revision are built locally from rows the services
   wrote. The 510 Stage 1.6 split rows repeat a resume conversation as `[user -> questions]`. The 380 Stage 1.7
   rows restate a sampled row's opening in varied conversational English over the same source context and the same
   assistant target, plus a small general-guidance set; the builder is deterministic at seed 42 and calls no
   provider.

## Source material and privacy

- No real user's resume, CV or biodata is in this dataset. The resume conversations use synthetic or explicitly
  licensed, de-identified profiles; real personal documents were never collected for training.
- Recruitment and event mail in the rows is synthetic.
- The dataset quotes public pages. It does not copy their full text; a row's context is the excerpt the
  conversation needed, and the answer cites it.

## Known limits

- Source pages age. A deadline, salary, eligibility claim or course structure in a row was true when the page was
  read, not when you read this.
- The corpus is one workflow and mostly English; it does not represent the spread of career questions.
- `eval.jsonl` comes from sources that are disjoint at the URL and title level from `train.jsonl`, but both splits
  were written by the same generator family. A model trained on this data can therefore look stronger on
  `eval.jsonl` than on items a person writes from scratch, and it does: selection/draft separation scores 83.33%
  on the held-out split and 0.00% on a fresh hand-authored suite, and email triage 88.89% against 66.67% fresh.
  Trust the fresh numbers for unseen behaviour.
- Structured tasks remain the weakest part of the corpus: email triage and selection/draft separation are the two
  weakest tasks in the trained model's evaluation.

## Citation

If you use this dataset, cite the White Circle Halo Competition submission *Readiness-first career agent:
question-first resume diagnosis with grounded action plans* (team lead `@ranadebsaha`).
