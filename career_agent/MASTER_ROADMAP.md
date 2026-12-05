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

### Phase 1 — Data and synthetic conversations (current)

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
- [ ] Run the expanded corpus collection with `--limit 100`; confirm every category yields at least 35 valid English source records before proceeding.
- [ ] Generate approximately 1,500–3,000 train and 250–350 evaluation rows; run contamination validation and audit 100 random training rows.
- [ ] Upload `ranadebsaha/career-opportunity-agent-data` privately to Hugging Face.

### Phase 2 — Baseline and SFT

- [ ] Create `career_agent/configs/sft_gemma4.yaml` and `career_agent/eval_agent.py`.
- [ ] Run three-seed baseline evaluation of `google/gemma-4-26B-A4B` on the held-out evaluation set.
- [ ] Launch Halo Stage 1 SFT via `whitehalo`; save the checkpoint.

### Phase 3 — GRPO

- [ ] Create `career_agent/configs/grpo_gemma4.yaml` for WhiteCircle US-region reward environment `5c5e3dcd-d703-4912-9bc4-aeba45c667c9` and Baseten sandbox.
- [ ] Run a 15-step credit-burn test, then the full GRPO run.
- [ ] Run three-seed Base vs. SFT vs. SFT+GRPO evaluation; upload model privately.

### Phase 4 — Product and publication

- [ ] Build the Lovable UI: resume upload, diagnostic chat, micro-roadmap, calendar `.ics` export, Gmail OAuth, and Refresh Updates tracker.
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
- Generated datasets remain uncommitted under `career_agent/data/`; credentials stay only in `.env` and are never logged or committed.
- Intended platforms: WhiteCircle, Google DeepMind Gemma 4, Modal, Baseten, Nebius, OpenRouter, Mistral, Firecrawl, Tavily, Hugging Face, and Lovable. Final writeup lists only platforms actually used and explains their use.

## Next Safe Action

Dispatch the GitHub Actions dataset pipeline with the approved secrets and inspect its redacted output. Do not treat partial output as a valid dataset: require a successful contamination check and complete the 100-row audit before training.
