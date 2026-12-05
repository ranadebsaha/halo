# Career & Opportunity Agent — Master Roadmap

> **Agent self-update rule:** Every coding assistant must update both **Live Progress Tracker** and **Idea & Architecture Updates** in this file immediately after changing code, fixing a bug, completing a milestone, or applying any user-requested idea update, before ending its turn.

## Product and Architecture

Goal-First Career & Opportunity Agent helps freshers, graduates, and early-career candidates pursue a specified career goal using only evidence supplied in each conversation's source context.

- **Grounding and adaptive precision:** Evaluate the resume and goal first. Recommend direct applications when job-ready; otherwise prescribe only the smallest useful set of supplied learning resources. Never invent a link, video index, course week, event, or job detail.
- **Diagnostic:** A four-turn `user → assistant → user → assistant` exchange. The first assistant asks exactly three or four numbered scenario questions before the fit verdict.
- **Live JD matching:** Grounded in supplied private, startup, and graduate job descriptions.
- **Learning and events:** Exact playlist video indices, titles, and URLs; NPTEL/SWAYAM facts only when present in the context; goal-aligned events from supplied sources.
- **Calendar:** Strict JSON with `title`, `start`, `end`, `location`, `reminder_minutes`, `url`, and `notes`.
- **Mail and celebration:** Status is one of `Applied`, `Shortlisted`, `Coding Test`, `Interview Scheduled`, `Selected/Offer/Winner`, or `Rejected`; actionable statuses receive a 48-hour checklist. Selection, offer, and win messages yield distinct LinkedIn and X drafts.
- **Language:** 90% English and 10% Bangla, Hindi, Hinglish, Marathi, or Odia. JSON keys, source titles, and URLs remain verbatim.

Pipeline: `scrape_corpus.py` → raw train/eval corpora → `generate_dataset.py` → processed JSONL → `check_contamination.py` → private Hugging Face dataset → Halo SFT → GRPO → three-seed evaluation → public model, dataset, writeup, and app.

## Competition Guardrails and Track

- Use `whitehalo==1.3.0`; training must use Halo, never standalone TRL or Unsloth.
- Active primary track: `ft-gemma`, model `google/gemma-4-26B-A4B` (Gemma 4 MoE, 26B total / roughly 4B active, 256K context). Halo supports Gemma 4 MoE for SFT and GRPO. Backup only: `ft-hf`, `Qwen/Qwen3-8B`.
- Private working repository: `ranadebsaha/halo-private`, branch `work`. Public final fork: `ranadebsaha/halo`. Keep work private; do not push to the public fork, publish to Hugging Face, publish a writeup, or post publicly without the participant's explicit instruction in that conversation.
- The `halo-competition` GitHub App must remain installed. Push private work as it is completed so the App can record it.
- Final post-training submission requires public training/eval code, dataset, model, public writeup with **Platforms used**, an X post in `finetune.post`, and a three-seed base-versus-trained evaluation. The official manifest and current competition rules are authoritative if dates or scoring descriptions conflict.
- Participant-provided planning target: Dec 13, 11:59 PM PT / Dec 14, 1:29 PM IST. Verify against the current official rules before final submission.
- Planned judging targets: objective evaluation including unseen fresh test items across three seeds; real-world usefulness; audited, contamination-free data; and a clean public writeup.

## Live Progress Tracker

### Phase 1 — Data and synthetic conversations (complete initial batch)

- [x] Built `scrape_corpus.py`, `generate_dataset.py`, and `check_contamination.py`.
- [x] Passed the prior `--limit 5` smoke test with 0% contamination.
- [x] Hardened provider generation: bounded exponential backoff with jitter, shared temporary cooldowns, safe task cancellation/collection before client shutdown, strict four-turn diagnostic validation, and source-only URL enforcement.
- [x] Added a balanced `dsa_prep` source category and grounded generation tasks for adaptive DSA plans, ATS/resume and portfolio guidance, mock interviews, outreach templates, and 48-hour preparation.
- [x] Made Baseten, OpenRouter, and Nebius the default generation providers; OpenAI and Mistral are now opt-in through `--include-reserved-providers`.
- [x] Expanded corpus discovery for all five categories: 27 NPTEL seed courses, diverse CS/AI/data/web/systems playlist seeds and searches, and broader job, event, and DSA queries.
- [x] Updated Tavily requests to use its required bearer-authentication header and capped each API search at its 20-result maximum while preserving the overall per-category corpus target across many queries.
- [x] Added key-redacted Tavily validation errors so a rejected request identifies its failing field rather than exposing only an HTTP status traceback.
- [x] Corrected the HackerRank DSA query to include search terms in addition to its `site:` filter, as Tavily requires.
- [x] Removed uncurated YouTube search discovery, added technical playlist relevance and spam rejection gates, widened individual DSA-practice URL coverage, relaxed valid NPTEL snippets, and exposed raw unique counts before the stratified split.
- [x] Removed the smallest-category cap from stratified splitting: each category now retains its own unique valid records up to `--limit`, with its own 85/15 split.
- [x] Added high-yield role, event, and topic-specific DSA discovery queries to raise the job, event, and practice-source floors.
- [x] Added a manually dispatched GitHub Actions runner that can scrape or reuse the raw corpus, generate 5,000 train and 400 evaluation rows, validate contamination, upload the processed dataset privately to Hugging Face, and preserve a GitHub artifact backup.
- [x] Hardened dataset generation against the 450-row run's recurring provider-output failures: raw JSON string control characters are accepted, unsupported NPTEL Week/Module labels are explicitly forbidden, and event prompts retain only their main URL.
- [x] Added a second NPTEL-label safeguard after the 450-row run reached 444 saved rows: unlabeled NPTEL records carry an explicit no-number note, and otherwise grounded responses neutralize invented Week/Module number references instead of being discarded.
- [x] Generated and audited the initial batch: 450 train rows and 70 held-out evaluation rows.
- [x] Ran `check_contamination.py` on the initial batch with zero contamination.
- [x] Uploaded the validated dataset privately to `ranadebsaha/career-opportunity-agent-data` (dataset commit `fb500bf1a926b6ebd1c75317af58ca9fcc152556`).
- [ ] Run the expanded corpus collection with `--limit 100`; confirm every category yields at least 35 valid English source records before producing the next incremental batch.
- [ ] Generate further validated rows in phases, extending the private dataset after each successful incremental fine-tuning pass rather than waiting for one massive batch.
- [x] Keep the initial and all later dataset revisions private until explicit publication authorization.

### Phase 2 — Baseline and SFT

- [x] Created `career_agent/configs/sft_gemma4.yaml` and `career_agent/eval_agent.py` for attention-LoRA Gemma 4 SFT, exact Halo checkpoint resume, local Transformers/PEFT, direct vLLM, or OpenAI-compatible inference, three-seed evaluation, and deterministic grounding/format reports.
- [x] Fixed the attempted three-seed Gemma 4 baseline evaluator: base checkpoints without `tokenizer.chat_template` now use Gemma turn markers instead of calling `apply_chat_template`. The prior 210 failed row results are diagnostic-only.
- [x] Batched local baseline generation at 16 conversations per GPU call with left padding and an explicit pad token. Resume diagnostics batch both generated turns, and each seed emits a flushed completion/timing line.
- [x] Completed the H200 `career-gemma4-baseline-v4` evaluation: 70 held-out rows across seeds 42, 43, and 44 (210 rows total), with 0 failed rows. URL citation grounding was 60.00%, URL hallucination 40.00%, URL-grounding row accuracy 92.86%, video-index grounding 100.00%, and video-index row accuracy 90.00%; all four task-format metrics were 0.00% (resume diagnostic, calendar schema, email triage schema, and LinkedIn/X draft separation).
- [x] Fixed Stage 1 SFT preprocessing for the base checkpoint's missing tokenizer template with a project-owned Gemma turn template and `force_chat_template: true`; the failed run reached no optimizer step and remains non-result-bearing.
- [x] Created the dedicated `career_agent/configs/sft_qwen3.yaml` fallback: Qwen3 8B attention-and-MLP LoRA, its own assistant template, non-reentrant checkpointing, and the same private curated dataset. It is not a track switch and must not be used unless `ft-hf` is explicitly selected.
- [x] Ran the three-seed baseline evaluation of `google/gemma-4-26B-A4B` on the 70 held-out rows and retained the JSON/Markdown reports outside the checkout.
- [x] Completed Stage 1 attention-LoRA SFT on H200: 2.0 epochs / 72 steps, train loss 0.7803, eval loss 0.7181, and eval mean-token accuracy 78.06%. The resulting adapter is private at `ranadebsaha/career-agent-gemma4-lora` (`checkpoint-72`).
- [x] Completed post-SFT H200 evaluation across seeds 42, 43, and 44: 210 rows, 0 failures, 92.31% URL citation grounding, 7.69% URL hallucination, 94.29% URL-grounding row accuracy, 100.00% video-index grounding, 92.86% video-index row accuracy, and 14.29% LinkedIn/X separation. Resume diagnostics, calendar JSON, and email-triage JSON each remain at 0.00%.
- [ ] Modal B200 is card-gated and is therefore skipped. First preview a Hugging Face Job without submission; use it only when existing HF credits permit the requested hardware without adding payment. Otherwise use another already-active card-free resource.
- [ ] If Gemma 4 capacity is unavailable on an eligible resource, explicitly select the `ft-hf` fallback, update the manifest and submission description together, then use `sft_qwen3.yaml` with `Qwen/Qwen3-8B`.
- [ ] Run incremental SFT passes from the latest checkpoint as more validated rows arrive; keep the app and pipeline model IDs aligned with the current private checkpoint.

### Phase 3 — GRPO

- [x] Created `career_agent/configs/grpo_gemma4.yaml` for the WhiteCircle US-region environment `5c5e3dcd-d703-4912-9bc4-aeba45c667c9`. It is intentionally gated on a prompt-only private RL dataset revision and preserves the Stage 1 attention-LoRA shape.
- [x] Added `generate_dataset.py --export-rl-prompts` to derive local, prompt-only GRPO rows (`example_id`, `task_type`, `prompt`) from SFT JSONL. It retains only system/user context and rejects malformed rows, duplicate IDs, and any attempt to overwrite an existing export.
- [x] Exported and privately uploaded `rl/grpo_train.jsonl`: 450 prompt-only rows under `prompt`, with system/user context only and no SFT assistant targets, to `ranadebsaha/career-opportunity-agent-data`.
- [x] Wired GRPO readiness to the private Stage 1 LoRA adapter (`ranadebsaha/career-agent-gemma4-lora@checkpoint-72`, whose base is `google/gemma-4-26B-A4B`) and the separate local vLLM rollout server at `127.0.0.1:8000`; the server starts from the base and receives the initialized policy through Halo weight sync. The NCCL rendezvous uses port 62016, outside the Linux ephemeral range.
- [x] Verified the Compose/GRPO rollout contract: `docker-compose.vllm.yml` host networking exposes vLLM at `127.0.0.1:8000` and supplies NCCL weight transfer, token IDs, and processed logprobs; the GRPO config owns the separate `62016` sync rendezvous, private `checkpoint-72` initialization, prompt-only `rl/grpo_train` / `prompt` input, and the WhiteCircle US environment ID. No Compose change is required.
- [x] Fixed the failed `career-gemma4-grpo-smoke15` initialization: `model_revision: checkpoint-72` incorrectly treated a repository subfolder as a Hub Git ref and failed before dataset processing. GRPO now builds `google/gemma-4-26B-A4B` and restores the locally staged private `checkpoint-72` through Halo's PEFT checkpoint-resume path; the private job bootstrap must download that subdirectory before launch.
- [x] Fixed the next `career-gemma4-grpo-smoke15` startup failure: the job-mounted RL data is a local file at `/dataset/rl/grpo_train.jsonl`, not a Hub split selector. Halo recognizes `.jsonl` as a data file and deterministically creates the configured 15% test split, so GRPO now names that mounted path directly.
- [ ] Reserve two H200 GPUs on the same host for the 15-step smoke test: one exclusively for vLLM and one exclusively for the trainer. Online GRPO cannot run safely on a one-GPU container because rollout serving and trainer weight sync require disjoint GPUs.
- [ ] Run a 15-step credit-burn test, then the full GRPO run.
- [ ] Apply WhiteCircle-rewarded GRPO after the iterative SFT checkpoint is stable, then run three-seed Base vs. SFT vs. SFT+GRPO evaluation and upload the model privately.

### Phase 4 — Product and publication

- [ ] Build the Lovable UI: resume upload, diagnostic chat, micro-roadmap, calendar `.ics` export, Gmail OAuth, and Refresh Updates tracker.
- [ ] During background corpus, SFT, or GRPO jobs, advance the UI/app flow, email/calendar workflows, and evaluation/config preparation instead of waiting for jobs to finish.
- [ ] Write public writeup with three-seed metrics and a **Platforms used** section.
- [ ] On explicit participant authorization, publish the dataset/model and final code, complete the manifest and submission description, and post the public demo.

## Idea & Architecture Updates

- 2026-12-05: Dataset generation now treats provider timeouts, transport errors, 429s, and transient 5xx failures as retryable. A per-provider shared cooldown reduces concurrent retry storms. All created tasks are awaited or cancelled before `httpx.AsyncClient` closes, preventing the observed closed-client runtime errors.
- 2026-12-05: Prompting and validation now require the diagnostic assistant's first turn to contain exactly three or four numbered, line-separated questions and no other questions. Assistant URLs are accepted only when copied from the row's source context, including rejection of unsolicited cloud/AWS links.
- 2026-12-05: Corpus collection now requires a balanced `dsa_prep` category from verified LeetCode, Codeforces, CodeChef, GeeksforGeeks, HackerRank, and InterviewBit practice pages. New task types cover level-appropriate DSA, resume/portfolio, system-design and behavioral mocks, outreach, and 48-hour interview preparation without adding URLs outside each row's context.
- 2026-12-05: Default generation order is Baseten, OpenRouter, then Nebius, with discovery preferring Qwen 2.5 72B, Llama 3.3 70B, and DeepSeek instruct-capable models when exposed. OpenAI and Mistral require the explicit `--include-reserved-providers` flag to conserve their credits.
- 2026-12-05: Expanded corpus scaling inputs to avoid `stratified_split` being limited by scarce NPTEL or playlist records. The scraper now has 27 NPTEL course seeds plus broader official NPTEL queries, additional CS/AI/data/web/systems playlist seeds and searches, and wider job, event, and DSA query coverage. Validate the actual accepted count after each external crawl; source availability is dynamic.
- 2026-12-05: `--limit` is the desired retained-record count per category, not a Tavily page size. Each Tavily request now uses its required bearer-authentication header and at most 20 results; the expanded query set supplies enough candidate pages.
- 2026-12-05: Tavily failures now retain the category, query, status, and redacted response detail. This makes endpoint validation errors diagnosable without printing credentials.
- 2026-12-05: Tavily rejects a query composed only of a `site:` operator. The HackerRank tutorial query now includes `JavaScript practice` and remains constrained to the intended domain path.
- 2026-12-05: Playlist quality now comes only from the curated seed list; scraped YouTube search results are no longer admitted. A playlist needs technical/educational title or description evidence, at least five videos, and no blocked spam terms. The scraper prints raw unique counts for every category before splitting so a limiting category is immediately visible.
- 2026-12-05: Corpus splitting no longer equalizes all categories to the smallest source pool. It sorts and caps each category independently, then assigns 15% of that category to evaluation, preserving zero source URL/title overlap across the split.
- 2026-12-05: Added `.github/workflows/cloud_dataset_pipeline.yml` for a card-free, manually dispatched GitHub Actions run. It accepts corpus and generation limits plus scrape reuse, receives provider and Hugging Face credentials only through GitHub secrets, validates contamination before upload, writes processed JSONL to the private `ranadebsaha/career-opportunity-agent-data` dataset repository, and backs up `career_agent/data/` as a workflow artifact.
- 2026-12-05: `generate_dataset.py` now parses otherwise-valid provider JSON containing raw control characters inside strings with non-strict JSON decoding. Event source contexts remove embedded URLs while preserving the event's main URL, preventing form/registration links from being cited. Learning-roadmap and email-triage prompts forbid `Week N` or `Module N` when the source contains only lecture codes or video labels.
- 2026-12-05: NPTEL records without a literal `Week N` or `Module N` label now add a source-context reminder that no such numbers may be cited. Validation replaces an assistant's ungrounded Week/Module number reference with neutral syllabus wording before enforcing the remaining grounded-label check, preserving otherwise valid rows.
- 2026-12-05: Adopted phased fine-tuning: begin with a validated 400–500 train / 60–80 evaluation-row batch (450/70 by default), test the initial Gemma checkpoint in the pipeline and UI early, then continue SFT from the latest checkpoint as validated data grows. Run WhiteCircle-rewarded GRPO only after that iterative SFT checkpoint is stable, and update app/pipeline model IDs for each private checkpoint.
- 2026-12-05: Planned a sustainable cadence of roughly 2–3 weekday hours and 10+ weekend hours. Background generation and training time is reserved for parallel UI/app, email/calendar, evaluation, and configuration work.
- 2026-12-05: Adopted card-free, credit-aware execution: do not use bank cards, debit cards, or UPI, and skip a provider or execution path that requires a card on file. Use only active card-free credits or platforms; retain retry-safe provider generation and keep development artifacts private until explicit publication authorization.
- 2026-12-05: Phase 2 now has a Gemma 4 attention-LoRA SFT config aligned with Halo 1.3.0's shipped Gemma/PEFT recipes: SDPA, completion-only `messages` training, rank-32 attention adapters, gradient checkpointing, a 4K sequence budget, private Hub splits, and exact `resume_from_checkpoint` support. The evaluator runs seeds 42/43/44 through local Transformers/PEFT, a direct vLLM model/adapter path, or an OpenAI-compatible endpoint and reports URL/video grounding, resume-diagnostic structure, calendar/email JSON schemas, and LinkedIn/X separation as JSON and Markdown.
- 2026-12-05: The initial dataset milestone is complete: 450 train and 70 evaluation rows passed contamination checking with zero contamination and were uploaded only to the private `ranadebsaha/career-opportunity-agent-data` dataset repository (commit `fb500bf1a926b6ebd1c75317af58ca9fcc152556`). Baseline and SFT remain unrun.
- 2026-12-05: Modal CLI availability alone is not authority to use Modal GPUs. Any Modal launch must first be confirmed as covered by active card-free access and must never trigger adding a bank card, debit card, or UPI payment. If that condition is not met, skip Modal and use another already-active card-free resource; do not substitute an unverified paid service.
- 2026-12-05: Added `career_agent/modal_sft.py`, an inert Modal launcher for the three-seed base evaluation and initial Gemma 4 SFT. It pins the Blackwell Halo 1.3.0 image and `whitehalo==1.3.0`, receives the private Hugging Face token only through an existing Modal secret, downloads only `train.jsonl` and `eval.jsonl` to a persistent volume, and writes reports/checkpoints outside the checkout.
- 2026-12-05: Modal B200 was confirmed to require a payment method, so it is excluded. Hugging Face Jobs is the first alternative to inspect through `--dry-run`; its H200 Halo 1.3.0 route is permitted only when existing credits cover it without adding payment. Added a dedicated Qwen3 8B fallback config rather than reusing Gemma 4 model or chat-template settings.
- 2026-12-05: The initial three-seed Gemma 4 baseline failed on all 210 evaluated rows because the base tokenizer has no `chat_template`. `eval_agent.py` now preserves tokenizer-provided templates and otherwise formats Gemma turns with `<start_of_turn>` / `<end_of_turn>` markers plus a model-generation turn; non-Gemma tokenizers use role-prefixed text. Rerun the baseline before interpreting any metrics.
- 2026-12-05: The corrected H200 baseline then reached the 30-minute job limit because local `model.generate()` ran one row at a time. The evaluator now has `--batch-size` (default 16), left-pads local tokenizer inputs, supplies `pad_token_id`, batches both resume-diagnostic turns, and prints a flushed per-seed elapsed-time summary. Rerun all three seeds with the new evaluator before interpreting metrics.
- 2026-12-05: The batched H200 baseline (`career-gemma4-baseline-v4`) completed all 210 evaluations across seeds 42/43/44 with no failed rows. It established a 60.00% URL citation grounding rate, 40.00% URL hallucination rate, 92.86% URL-grounding row accuracy, 100.00% video-index grounding accuracy, and 90.00% video-index row accuracy; resume diagnostics, calendar JSON, email triage JSON, and LinkedIn/X separation each scored 0.00%, leaving clear SFT targets.
- 2026-12-05: Stage 1 SFT (`career-gemma4-sft-stage1`) failed before any optimizer step because `google/gemma-4-26B-A4B` does not bundle `tokenizer.chat_template`. The SFT config now pins a project-owned plain Gemma turn template, maps assistant turns to `model`, and sets `force_chat_template: true`; it deliberately does not use Halo's RL reasoning-effort template.
- 2026-12-05: The corrected Stage 1 Gemma 4 LoRA SFT completed on H200 after 72 steps (2.0 epochs), reaching train loss 0.7803, eval loss 0.7181, and eval mean-token accuracy 78.06%. Its private `checkpoint-72` adapter was uploaded to `ranadebsaha/career-agent-gemma4-lora`.
- 2026-12-05: Post-SFT three-seed evaluation completed all 210 rows without failures. URL citation grounding improved from 60.00% to 92.31%, URL hallucination fell from 40.00% to 7.69%, URL-grounding row accuracy rose from 92.86% to 94.29%, video-index row accuracy rose from 90.00% to 92.86%, and LinkedIn/X separation rose from 0.00% to 14.29%; resume diagnostics, calendar JSON, and email-triage JSON remain at 0.00% and are the next quality targets.
- 2026-12-05: Stage 2 uses Halo online GRPO with the WhiteCircle US-region environment. A prompt-only RL split is required before launch: using Stage 1's complete `messages` conversations would include target assistant replies in rollout prompts. Keep the adapter, RL dataset revision, rewards, and all artifacts private until explicit publication authorization.
- 2026-12-05: `generate_dataset.py` now has a provider-free, local-only `--export-rl-prompts` mode. It converts SFT rows into GRPO rows with a `prompt` conversation made solely of system/user turns, dropping all assistant targets before the private dataset upload.
- 2026-12-05: The private GRPO dataset is ready at `rl/grpo_train.jsonl` with 450 prompt-only rows. `grpo_gemma4.yaml` selects that Hub split, starts from the private Stage 1 `checkpoint-72` LoRA adapter over the Gemma 4 base, and uses a separately served base model at `127.0.0.1:8000` for rollout weight sync. No SFT assistant response is present in a rollout prompt. Its weight-sync rendezvous uses port 62016 rather than ephemeral port 51216.
- 2026-12-06: The GRPO smoke job exposed that Hugging Face `revision` selects a Git ref, not a repository directory. The Stage 1 `checkpoint-72` adapter must therefore be downloaded into the job filesystem and passed through Halo's local `resume_from_checkpoint` path while `model_name_or_path` remains the Gemma 4 base; this preserves the intended LoRA initialization and prevents an invalid-revision failure before preprocessing.
- 2026-12-06: The next smoke-job failure showed that the private dataset repository is mounted at `/dataset`, rather than loaded through its Hub identifier. `grpo_gemma4.yaml` now names `/dataset/rl/grpo_train.jsonl`; Halo's file loader reads `.jsonl` as a single Dataset and applies its deterministic, cache-backed `test_size: 0.15` split. Prompt-only `prompt` conversations remain unchanged.
- Generated datasets remain uncommitted under `career_agent/data/`; credentials stay only in `.env` and are never logged or committed.
- Intended card-free platforms: WhiteCircle, Google DeepMind Gemma 4, Hugging Face, Baseten, Nebius, OpenRouter, Firecrawl, Tavily, and Lovable. Use Modal or any other provider only when it is available without a card requirement. Final writeup lists only platforms actually used and explains their use.

## Next Safe Action

On an eligible card-free resource, start a separate vLLM server for the Gemma 4 base at `127.0.0.1:8000`, then run the 15-step WhiteCircle GRPO credit-burn test from the private Stage 1 adapter. Keep every checkpoint, dataset, report, model, writeup, and release action private until explicit participant authorization.
