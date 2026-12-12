# Goal-First AI Career & Opportunity Agent

## Competition

White Circle Halo Post-Training Competition. The competition rules and organizer announcements are authoritative for the cutoff. The current upstream announcement is Dec 13, 11:59 PM PT (Dec 14, 7:59 AM UTC); verify the current Terms again before final submission. All training uses `whitehalo==1.3.0`.

## Track and model

Primary: `ft-gemma` with `google/gemma-4-26B-A4B`. Backup only: `ft-hf` with `Qwen/Qwen3-8B`.

## Audience and objective

The agent helps freshers, tech and engineering graduates, and general graduates pursue concrete career goals using only evidence supplied in its conversation context.

## Headline outcome and scope

This is a readiness-to-action system, not a generic conversational career assistant. Given a reviewed candidate profile, target role and verified source context, it must:

1. Ask exactly three or four relevant scenario questions before reaching a verdict.
2. Explain the readiness verdict and smallest material skill gaps using only supplied evidence.
3. Produce an editable, prioritized action plan containing only verified jobs, learning resources and events, with a source and selection reason for every recommendation.
4. Carry accepted actions into calendar, application tracking and recruiter-mail follow-through without inventing status or outcomes.

The trained model's measurable performance on this workflow is the primary competition artifact. The web application is the focused demonstration layer. UI breadth, visual novelty, durable chat memory and unrelated assistant features are out of the critical path until the model and evaluation gates pass.

## Acceptance scorecard

Stage 1.2 cannot become the final candidate merely because training finishes or token-level evaluation looks healthy. It must pass all of the following:

- Resume diagnostic becomes meaningfully non-zero on the isolated deterministic evaluation and follows the exact question contract.
- URL citation grounding and hallucination do not materially regress from Stage 1.1.
- Video-index grounding, calendar schema, email schema and social-draft separation do not materially regress.
- A fresh judge-style suite, isolated from training and the existing held-out set, confirms the improvement.
- A small general instruction-following regression check remains healthy.
- Base and trained scoring run through one documented command with pinned inputs and retained logs.

No threshold may be relaxed after looking at Stage 1.2 outputs merely to make the candidate pass. Exact numeric acceptance margins must be fixed before the paired evaluation is launched.

## Required capabilities

1. Analyse a resume and target role, then ask three or four scenario-based diagnostic questions.
2. Match against supplied real private, startup, or graduate job descriptions and identify exact skill gaps.
3. Recommend only supplied YouTube playlist videos and free NPTEL modules, plus supplied goal-aligned events and application links.
4. On an application to a seminar, workshop, hackathon, or interview, emit a calendar payload with title, date/time, reminder, and URL for Google Calendar or `.ics` integration.
5. Classify recruiter and organizer mail as Applied, Shortlisted, Coding Test, Interview Scheduled, Selected/Offer/Winner, or Rejected; provide a 48-hour preparation checklist for tests/interviews; on a selection, offer, or win, create distinct LinkedIn and X posts.

## Stack

Tavily, Firecrawl, and `yt-dlp` collect sources. Nebius Token Factory is the primary OpenAI-compatible generation endpoint, with Baseten and OpenRouter fallbacks. The WhiteCircle US-region reward environment is `5c5e3dcd-d703-4912-9bc4-aeba45c667c9`; Hugging Face supports private dataset/model storage. The web product is local-only during development and uses a local SQLite persistence adapter when persistence begins. Any cloud database, storage, host, or deployment is a later explicit decision. Credentials remain in `.env` and are never logged.

## Iterative training and product workflow

1. Generate and validate an initial practical batch of 400–500 train rows and 60–80 evaluation rows (default: 450/70), rather than training on tiny 100–200-row slices or waiting for a massive first batch.
2. Train the initial SFT checkpoint on `ft-gemma` through `whitehalo==1.3.0`; use `ft-hf` with `Qwen/Qwen3-8B` only as the fallback track/model.
3. Wire and test that private checkpoint with the pipeline and UI early. As additional validated rows are generated, run follow-up SFT passes from the latest checkpoint, then update the private model IDs used by the app and pipeline.
4. After iterative SFT is stable, run WhiteCircle-rewarded GRPO and evaluate Base, SFT, and SFT+GRPO across three seeds before any publication decision.

## Work rhythm and cost guardrails

- Plan roughly 2–3 hours on weekdays and 10+ hours across Saturday and Sunday. While background generation or training runs, advance UI/app flow, email/calendar integration, and evaluation/configuration preparation.
- Do not use bank cards, debit cards, or UPI. Skip any provider or execution path that requires a card on file, including Meta or Modal when card-gated; use only active card-free credits and platforms such as WhiteCircle, Hugging Face, Baseten, Nebius, OpenRouter, Tavily, Firecrawl, and Lovable.
- Keep retry-safe provider generation enabled. Keep all development work in `ranadebsaha/halo-private` on `work` and in private Hugging Face repositories. Make nothing public or submit it without explicit participant authorization in that conversation.

## Data guarantees

The corpus has an 85% train / 15% evaluation split with no URL or title overlap. Generated responses may cite only material in their row's prompt context. `career_agent/data/` is ignored by Git; datasets go to Hugging Face and files over 10 MB are never committed.

### Pipeline and resume-data safeguards

The reusable pipeline is staged and resumable: collect source provenance, generate grounded conversations, validate schemas/citations/duplicates/split isolation, warm-start SFT from the current adapter, evaluate, then prepare GRPO. A dry run never reads credentials, calls providers, launches jobs, uploads, or publishes. Local pipeline manifests default to `career_agent/.pipeline_runs/`, which is Git-ignored for easy inspection; a live stage records query hashes and source provenance, but never records a credential.

Before a live generation run, the offline pipeline preflight must match the selected named profile. Stage 1.1 remains the historical 600-row, 510/90 profile; Stage 1.2 is the prepared 360-row, 306/54 profile. At least 25 reviewed source records must be validated, required source categories must remain isolated across train/evaluation, and the recipes must use fresh optimizer state. Stage 1.2 starts a new LoRA/optimizer/scheduler from the standalone Stage 1.1 full model and never resumes an earlier SFT or failed GRPO trainer state.

Validation rejects known job-board/repost domains. Structurally valid search results still require primary-source review: company hiring, salary, visa, interview, deadline, and selection claims may come only from an official employer, university, government, or other reviewed first-party source. Aggregators never become training evidence merely because a search API returned them.

The live generation handoff is `python -m career_agent.pipeline.run generate`. It produces a new timestamped, isolated batch under `career_agent/.pipeline_runs/`, preserves the exact task allocation and split, and automatically runs the existing contamination checks. It may call the configured text-generation providers, but it never uploads to Hugging Face, starts SFT/GRPO, merges a model, or makes anything public. Human review and a versioned private-dataset step remain mandatory between generation and incremental SFT.

Live generation must report its active provider/model and durable progress. Each completed validated row is flushed immediately to its isolated batch, and a retry over that same batch resumes already written example IDs; a stalled silent run is not treated as productive work.

After generation, the dataset-preparation stage merges the original validated rows with the new batch and renames new example IDs deterministically to avoid collisions. It must pass combined contamination and split-isolation validation before a human reviews it or any private Hugging Face dataset revision is uploaded.

The prepared revision also contains `rl/grpo_train.jsonl`, made only from the combined SFT train split after assistant messages are removed. GRPO must consume this prompt-only file, never the full SFT conversations.

Private dataset upload is a separate explicit stage. It verifies the approved row counts, confirms the existing Hugging Face dataset repository is private, writes to a named revision branch, records the commit OID locally, and never starts training or publication. No credential is serialized or printed.

The first approved incremental revision is private `ranadebsaha/career-opportunity-agent-data@stage1-1-20261206-960x160`, commit `81ac150993df6aae05bd037c47f820a6da519be8`. It contains 960 SFT train rows, 160 held-out evaluation rows, and 960 prompt-only GRPO rows. Incremental SFT must pin this revision and initialize from a temporary merge of Stage 1 `checkpoint-72`; it must create a new LoRA, optimizer, scheduler, and output directory rather than restore old trainer state.

An HF dataset-repository volume is a directory of files, not a local Hugging Face `DatasetDict`. The SFT job bootstrap must therefore load the pinned `train.jsonl` and `eval.jsonl` as explicit `train` and `test` splits, verify their 960/160 counts, and write an ephemeral `save_to_disk` directory before Halo starts. It must not point Halo at the mounted repository root or re-split the curated evaluation rows with `test_size`.

Because incremental SFT trains a fresh LoRA over an ephemeral merge of the prior adapter, its saved `adapter_config.json` names that ephemeral merged directory as its base. The incremental adapter is therefore an intermediate checkpoint, not a standalone Hub artifact. Export must reconstruct the prior merge, merge the incremental adapter into it, persist the resulting full model, and verify that full model before evaluation or publication; editing the adapter's base path to the raw upstream model would silently omit the prior Stage 1 delta.

The first lossless Stage 1.1 export completed in HF Job `6b15aad2dccc34da945a8308`. It is a single 25,805,933,872-parameter Gemma 4 model with the Stage 1 and Stage 1.1 deltas folded into the same weights, stored privately as 11 full-model shards at `career-agent-gemma4-stage1-1-merged/`. Rebuilding it later needs no new training: merge the public base `google/gemma-4-26B-A4B` with the Stage 1 adapter (`checkpoint-72` in the private `ranadebsaha/career-agent-gemma4-lora` model repository) into an ephemeral Stage 1 base using `scripts/after_training/merge_peft_adapters.py`, then merge the Stage 1.1 adapter (`checkpoint-128` under `career-agent-gemma4-stage1-1-r2/` in the runs bucket) into that base — the same two-step pattern `career_agent/pipeline/jobs/run_stage1_2_export.sh` uses for Stage 1.2. The rebuild is verified only when it reports 25,805,933,872 parameters with 11 `model-*.safetensors` shards plus `model.safetensors.index.json`. Before deleting any merged copy, confirm both adapters are still where this paragraph says they are. HF Job `6b165fc95f905d9800642107` verified those shards and completed the Stage 1.1 evaluation; corrected rank-32 Stage 1 job `6b1668d85f905d9800642613` completed the paired baseline. Both sides produced 210/210 successful generations over the same 70 held-out rows and seeds 42/43/44. Stage 1 → Stage 1.1: URL grounding 92.11% → 96.31%, URL hallucination 7.89% → 3.69%, URL-row accuracy 93.33% → 96.67%, calendar schema 0.00% → 80.95%, email-triage schema 0.00% → 57.14%, and social separation 14.29% → 28.57%; video-row accuracy declined 92.86% → 92.38%, and resume diagnostics remained 0.00%. Stage 1.1 therefore passes the comparative gate for grounding and structured tasks with both limitations retained. The earlier Stage 1 GRPO checkpoint proves the topology and reward path only; it does not include the Stage 1.1 SFT update.

Fresh Stage 1.1 online GRPO smoke trainer job `6b16846b5f905d9800644477` completed 15/15 steps from the standalone Stage 1.1 model with a fresh optimizer, saved private adapter `career-agent-gemma4-stage1-1-grpo-smoke15/checkpoint-15`, and reported train loss 0.04043. The separate vLLM server and trainer formed NCCL weight sync, and Halo's parity probe measured 0.000 nats before training. WhiteCircle produced non-degenerate reward groups and learning updates, but the complete log contains repeated Event-level rate-limit failures and multiple groups with no valid reward. Competition projects currently start at 10 Events per fixed one-second window across all terms and keys. Future terms therefore use one concurrent completion, eight bounded retries and `on_error: invalid`, while the trainer allows 1,200 seconds for the 11-shard server to become ready. The checkpoint is a private smoke artifact, not an accepted quality improvement, until the same deterministic 70-row, seeds-42/43/44 comparison passes against standalone Stage 1.1.

That paired evaluation completed in HF Job `6b168aba5f905d98006448e3`, with 210/210 successful generations and zero failures on each side. Stage 1.1 → Stage 1.1+GRPO: URL citation grounding 95.92% → 95.02%, URL hallucination 4.08% → 4.98%, URL-row accuracy 96.67% → 97.62%, video-row accuracy 93.33% → 91.90%, calendar schema 85.71% → 80.95%, email schema 52.38% → 52.38%, social separation 28.57% → 38.10%, and resume diagnostics 0.00% → 0.00%. The regression in grounding, hallucination, video rows and calendar outweighs the narrower URL-row and social gains. The GRPO smoke therefore fails the overall quality gate; standalone Stage 1.1 remains the current candidate and the smoke checkpoint must not seed a longer run.

The next model iteration is Stage 1.2 targeted SFT, not a full data reset. Its 360-row consent-safe synthetic/licensed batch has been generated and locally validated: 306 train and 54 isolated held-out rows, comprising 240 resume diagnostics, 80 learning/video roadmaps, 20 calendar examples, and 20 email-triage examples across both splits. The batch was merged with the pinned Stage 1.1 revision, producing 1,266 train rows, 214 held-out evaluation rows, and 1,266 prompt-only GRPO rows. Combined schema, citation, split-isolation, and near-duplicate validation passed; all SFT IDs are unique and no assistant target appears in a GRPO prompt. The dataset is private at revision `stage1-2-20261208-1266x214`, commit `5c03cabd422e625e0c6ef6757564712d38be229c`. The H200 launcher dry-run verified its model, dataset and output mounts, 45-minute timeout, and byte-identical input bundle without submitting a job. The SFT recipe starts from the standalone Stage 1.1 full model with a fresh LoRA, optimizer, and scheduler, one epoch, and a lower `2e-5` learning rate. It uses Halo 1.3 activation checkpointing and never restores the failed GRPO or earlier SFT trainer state.

Stage 1.2 SFT completed privately in HF Job `6b18ff0c6c859043115374fa`. It saved rank-32 attention adapter `career-agent-gemma4-stage1-2/checkpoint-82` after 82 steps and one epoch over the 1,266-row combined train split, with train loss 0.6468. The packed in-job evaluation reported loss 0.6913 and mean-token accuracy 78.95% over 128 packed sequences; this is a training health metric, not a comparable task-quality result over the 214 raw held-out rows. The tokenizer warned about source sequences longer than the 4K training limit but the job completed successfully. A lossless export and paired task evaluation remain required before any acceptance or publication decision.

Stage 1.2 is accepted only if a paired deterministic evaluation shows a meaningful resume-diagnostic gain while preserving URL citation grounding, hallucination rate, video grounding, calendar schema, email schema, and social-draft separation. Fresh judge-style examples remain separate from both training and the existing held-out set.

Stage 1.3 is the targeted fix iteration for the verdict-first wall. Its 60-row consent-safe batch (45 train, 15 eval: 31+10 resume diagnostics, the rest learning/video/calendar/email retention) was generated and locally validated with zero contamination; all 41 resume rows are rubric-clean (3-4 numbered questions, no `?` in the analysis part). Merged with the Stage 1.2 dataset, the private revision `stage1-3-20261212-1311x229` (commit `bdfd0b24`, 1311 train, 229 held-out eval, 1311 prompt-only GRPO rows) passed combined validation. Stage 1.3 SFT ran from the standalone Stage 1.1 full model with a fresh rank-32 attention LoRA, 2 epochs at `5e-5`, completing 170 steps with train loss 0.6228 and packed-eval loss 0.6674 / mean-token accuracy 79.49% (slightly healthier than Stage 1.2). The private lossless export completed (11/11 shards, 25.8B params) after rebuilding the deleted Stage 1.1 base. A paired task evaluation remains required before any acceptance decision; the 5-row smoke eval already shows resume-diagnostic still 0.00% with verdict-first turn-1s, and a follow-up probe showed 0.00% even on train rows, so Stage 1.4 restructures every resume turn-1 to questions-only. UI work demonstrates the useful workflow but does not substitute for model/evaluation evidence or the competition's public reproducibility requirements.

Real resumes, CVs, and biodata are sensitive personal data. They are never collected from friends, users, or the open web for training by default. They may be used only after explicit written consent for the stated training purpose, de-identification (name, contact details, addresses, identifiers, employer-sensitive facts, and free-text identifiers removed), a documented retention/deletion policy, and an isolated split that cannot enter evaluation. Public/licensed resume examples and controlled synthetic profiles are preferred. Resume-diagnostic improvements require targeted, rubric-scored four-turn examples and a held-out diagnostic suite; adding more unreviewed resumes alone is not an acceptable quality strategy.

## Private web product blueprint

### Product story

A candidate arrives at a trustworthy career workspace, signs in, reviews a parsed profile and states a target role. Before recommending anything, the agent asks three or four scenario questions and returns an evidence-based readiness verdict. It then converts only verified jobs, resources and events into an editable prioritized execution plan. Accepted actions flow into calendar, application tracking and recruiter-mail follow-through. The interface always distinguishes source-backed facts, candidate-entered information and model suggestions, and never invents an opportunity, resource, employer claim, score or outcome.

The current web application is a private, local-first prototype. Its product brand is **RDS Career Atlas**. Local SQLite persistence, authenticated cookie-session boundaries, deterministic structured fixtures, and local Google OAuth are implemented. Typed live-model routes exist behind server-only configuration, but browser verification against the temporary private H200 endpoint remains explicitly deferred; Gmail and Google Calendar integrations do not exist. Client credentials remain only in the git-ignored backend `.env`. A task may improve the product without claiming that a provider, deployment, or external integration is live before that exact path is tested.

Guidance-chat memory is bounded request context, not persistent model state. The browser submits its active conversation on each call; the backend removes client-supplied system messages and forwards at most the latest 20 user/assistant messages and 24,000 characters alongside the trusted system prompt and current grounded source context. This allows follow-up questions within the open page. The transcript is intentionally not stored, so refresh, logout, or a new device starts a new conversation. Durable memory requires a separately approved user-scoped schema plus retention, deletion, summarization and context-budget rules.

The approved preparation path for temporary live verification is an authenticated HF Jobs vLLM server, not a permanent deployment. `career_agent/deployment/hf_jobs/submit_stage1_1_inference.sh` defaults to dry-run, mounts the private Stage 1.1 Bucket without copying its 51.6 GB weights, exposes only authenticated port 8000, and hard-stops after two H200 hours. The verified dry-run on 2026-12-08 submitted no job. A live launch, token export, and resulting compute charge still require explicit participant approval in the launch conversation; a public exposed port is prohibited.

### Design contract: Quiet Career OS

The application uses a quiet, editorial, professional career-workspace aesthetic. It must feel like a considered product, not a generic AI-generated landing page.

- **Product identity:** the product name is **RDS Career Atlas**. Use it in browser titles, public headers, navigation, sign-in copy, and user-facing product language. Keep `career_agent` only for internal source paths, API package names, and competition artefacts; do not show it as the product brand.
- **Typography:** Geist Sans for interface and body text, Geist Mono only for small technical metadata. Use one consistent scale: 12, 14, 16, 20, 24, 32, and 40 px. Body text is normally 14 or 16 px with relaxed line height.
- **Colour:** warm off-white page surfaces, white cards, deep ink/navy text and navigation, slate secondary text and borders, and a restrained teal/emerald accent for primary actions and positive status. Destructive states use accessible red. No purple-blue gradient branding, neon, rainbow accents, or arbitrary per-page colours.
- **Layout:** responsive 12-column container with readable maximum width. The authenticated workspace uses a left navigation rail, central task area, and optional right context/opportunity rail. On small screens, collapse navigation deliberately rather than shrinking desktop controls.
- **Components:** cards have subtle borders, 8-12 px radii, and low-elevation shadows. Buttons, inputs, empty states, tables, labels, chips, validation errors, loading states, and dialogs share one component vocabulary. Use Lucide React icons only where they clarify an action; never use emoji as an interface icon or decoration.
- **Motion:** use only short functional transitions (about 150-200 ms) for focus, disclosure, and feedback. No autoplay animation, floating blobs, parallax, cursor effects, or decorative motion.
- **Accessibility:** keyboard-first navigation, visible focus states, semantic landmarks, explicit form labels, sufficient contrast, touch targets of at least 44 px where practical, field-associated errors, and no colour-only meaning.
- **Content tone:** direct, calm, practical, and outcome-aware. The UI distinguishes verified source-backed facts from candidate notes or AI suggestions. It makes no hiring, selection, salary, visa, admission, or interview guarantee.

### Shared engineering rules

- Keep the private Next.js/TypeScript frontend and FastAPI backend under `career_agent/web/`; do not replace the existing Gradio prototype until the replacement is tested.
- Before each task, inspect the current implementation and the prior task's tests. Change only the requested task's scope. Do not reformat or redesign unrelated pages.
- Do not read `.env`, ignored datasets, checkpoints, or credentials. Never expose provider settings, OAuth secrets, refresh tokens, or model keys to the browser, test snapshots, logs, or repository.
- Mock mode stays the default until a live dependency is explicitly configured. A missing or incomplete integration must fail clearly; it must not silently return a mock answer labelled as live.
- Local persistence is the current approved boundary: use SQLite under a git-ignored local runtime path. Do not connect a cloud database, cloud storage, or hosted service while the product remains local-only.
- Local Google sign-in is the approved authentication target before Task 6. It uses only `openid`, `email`, and `profile`, an authorization-code callback on the FastAPI backend, and server-owned sessions. No Google client credential, token, code, state, or PKCE verifier may enter the repository, logs, browser storage, or agent context.
- Use request/response schemas, server-side authorization, user-scoped data queries, and explicit error handling. No protected API may trust a frontend-provided user identifier.
- Preserve source-context grounding in every model-facing feature. External jobs, events, resources, and URLs must come from verified stored context, not model invention.
- Do not install global tools, commit, push, deploy, publish, create cloud credentials, or start Hugging Face jobs unless the participant explicitly asks in that conversation.
- At each task end, run its focused tests plus frontend lint, typecheck, and production build when frontend code changes. Report changed files, commands, results, manual checks still needed, and follow-up risk.

### Task protocol for coding agents

Give Mistral Vibe one task at a time. Start it in **Ask** mode for planning or review; use **Accept Edits** only after the task scope is approved. Every implementation request begins with:

> Read `AGENTS.md`, `CLAUDE.md`, this specification, `MASTER_ROADMAP.md`, and only files relevant to the requested task. Do not read `.env`, ignored data, checkpoints, or secrets. Do not modify outside the stated scope. Do not commit, push, publish, deploy, create OAuth credentials, or run Hugging Face jobs.

If a manual visual change is made between tasks, the next agent first inspects the current diff and preserves it. It may repair regressions, but may not overwrite intentional participant UI decisions, change the design contract, or rebrand the application without asking.

After completing one task, the agent updates `MASTER_ROADMAP.md`, reports the verification result, and stops. When the participant says **"implement the next pending task"**, the agent may select only the next numbered, uncompleted task that is fully local and whose prerequisites are already documented as satisfied. It must inspect the current code and roadmap first, implement one task only, run its checks, update the roadmap, and stop again. It must stop and ask for explicit direction before any task that needs external credentials, Google OAuth configuration, a real model endpoint, cloud storage/database, deployment, publication, or a Hugging Face job. A pasted completion report is helpful for independent review, but is not required when the code, tests, and roadmap clearly record the prior task.

### Incremental build tasks

#### Task 0 - Current prototype audit and visual baseline

**Goal:** review the existing Next.js/FastAPI mock application before a redesign.

**Scope:** `career_agent/web/` only; no product code changes unless a broken test or build must be repaired.

**Acceptance:** identify routes, API contracts, mock/live boundaries, existing tests, and retainable visual elements. Confirm `pytest`, lint, typecheck, Vitest, and production build status.

#### Task 1 - Design tokens and reusable application shell

**Goal:** implement Quiet Career OS tokens and shared primitives without changing product behaviour.

**Scope:** frontend global CSS, font loading, shared layout, button/input/card/status components, and an icon dependency only if locally installed and locked.

**Acceptance:** consistent typography, spacing, focus states, responsive shell, no emoji, no broken existing route, and focused component tests where behaviour is introduced.

#### Task 2 - Professional landing page and public information architecture

**Goal:** replace the prototype homepage with a polished, restrained landing page.

**Scope:** homepage and shared public layout only. Include clear value proposition, three-step workflow, grounded-safety promise, privacy note, and a non-functional `Continue with Google` CTA that directs to the planned sign-in route.

**Acceptance:** responsive mobile and desktop presentation, accessible headings and CTA, no stock-like AI illustration, no invented metrics/testimonials, and existing workspace routes remain available.

#### Task 3 - Authentication screens and mock session flow

**Goal:** add sign-in, sign-out, protected-route UX, and account menu using a deterministic local mock session only.

**Scope:** frontend auth pages/components and backend mock auth contract. No Google OAuth call, real JWT signing, credential, or database.

**Acceptance:** unauthenticated users are redirected from workspace routes in mock mode; mock sign-in/out works; account menu has display name/avatar fallback and logout; tests cover route-guard states.

#### Task 4 - Data model and persistence boundary

**Goal:** define user-scoped persistence interfaces before storing personal information.

**Scope:** FastAPI schemas, repository/service interfaces, migrations or local-only storage adapter, and tests. Local development may use SQLite; production database remains a later explicit choice.

**Core entities:** user profile, onboarding answers, resume metadata, target role/company, diagnostic attempt, roadmap item/completion, source record, opportunity, event, application/participation item, mail status, and social draft.

**Acceptance:** every record is user-scoped server-side; data deletion/retention semantics are explicit; no raw resume file or credential is placed in Git; no frontend-provided user ID controls access.

#### Task 5 - Resume onboarding: upload, extraction, review

**Goal:** create guided onboarding: upload -> safe extraction -> editable profile review -> goal questions.

**Scope:** UI and mock/validated backend contract first. Add a real PDF/DOCX parser only after package, file-size limit, MIME validation, malware/scanning policy, retention behaviour, and storage location are approved.

**Acceptance:** supported file types and size limits are visible; rejected upload states are clear; extracted fields are always user-editable; resume content is not sent to a model without explicit user action; tests cover validation and rejected uploads.

#### Task 6 - Goal capture and target workspace

**Goal:** capture career intention, preferred roles, companies, work mode/location, and preparation focus; render the candidate's editable target workspace.

**Acceptance:** candidate controls inputs and can add/remove targets; no fabricated score appears yet; all form and empty states work on mobile and desktop.

#### Task 7 - Dashboard overview and grounded opportunity rail

**Goal:** create the authenticated workspace overview: readiness summary, next action, active roadmap count, and right-rail opportunity/event cards.

**Scope:** use deterministic fixtures and clearly label them mock until verified source storage is connected.

**Acceptance:** opportunities display provenance and external links only from supplied verified data; empty, loading, and error states are designed; no model-generated job facts or URLs are rendered as verified.

#### Task 8 - Diagnostic questions and readiness scoring

**Goal:** implement 3-5 role-specific scenario questions, answer capture, feedback display, and explainable readiness score.

**Scope:** mock scoring first; later model responses require typed validation and source context.

**Acceptance:** score is broken into understandable dimensions, not a black-box verdict; candidate can revise answers; feedback avoids guarantees; tests cover question count, validation, and score display.

#### Task 9 - Actionable roadmap and completion tracking

**Goal:** render a small prioritized roadmap with evidence-backed resources, completion states, and score-progress explanation.

**Acceptance:** each resource names verified provenance; completion changes are user-scoped and reversible; no ungrounded Week/Module/video index is displayed; checklist and progress UI are accessible.

#### Task 10 - Calendar, events, tracker, mail, and social drafts

**Goal:** build the workflow tools around real candidate activity.

**Scope:** calendar event editor plus `.ics`, goal-aligned events, application/participation tracker, email triage screen, and distinct LinkedIn/X draft screen.

**Acceptance:** calendar schema and `.ics` remain validated; actionable mail statuses show a 48-hour checklist; social drafts are only offered after a recorded selection/offer/win; Gmail OAuth is explicitly out of scope; all mock/live honesty rules remain intact.

#### Task 11 - Google OAuth, JWT, and session security

**Prerequisites requiring participant approval:** Google Cloud OAuth client is created by the participant; approved local and production redirect URLs are known; secure cookie domain/HTTPS strategy and persistence provider are selected.

**Goal:** replace mock auth with Google OAuth authorization-code flow, server-side token verification, short-lived access JWT, rotating refresh/session token in an HttpOnly/Secure/SameSite cookie, logout, and protected backend routes.

**Acceptance:** OAuth client secret stays server-side; CSRF/state/nonce/PKCE protections are present; tokens never reach local storage; authorization tests prove one user cannot access another user's resource; logout invalidates the server session; rate limits and audit-safe error logs exist.

#### Task 12 - Live model endpoint and typed structured inference

**Prerequisites requiring participant approval:** temporary private H200 endpoint is running, Stage 1 and valid Stage 2 adapters merge only in ephemeral storage, and server-only endpoint configuration is available locally.

**Goal:** connect `/api/chat` and then each structured workflow to the private model using typed parsing, validation, grounding checks, and clear fallback/error states.

**Order:** resume diagnostic -> calendar JSON -> job match -> email triage -> social drafts -> roadmap suggestions.

**Acceptance:** each endpoint has schema-validation tests for valid, malformed, and ungrounded model output; no route returns mock data marked live; requests contain minimum necessary candidate data and source context; the temporary private bucket export is retained only through verification and is replaced by one verified private model artifact before redundant bucket copies are explicitly cleaned up.

#### Task 13 - End-to-end quality, accessibility, and deployment preparation

**Goal:** verify the complete private product before a deployment decision.

**Scope:** Playwright flows, keyboard/accessibility checks, responsive visual review, API authorization tests, error-state review, privacy/retention review, and deployment runbook planning.

**Acceptance:** critical flows pass locally; no secrets in Git; no unauthorised public deployment; deployment proposal states host, cost/card implications, domain, OAuth redirects, HTTPS/cookies, database, file storage, deletion policy, monitoring, and rollback. Deployment itself needs a separate participant instruction.

## Participant-directed product flow rebuild

This section is the product-flow authority for work after Task 13. It translates the participant's December 7 walkthrough into an implementation sequence. Existing security, privacy, grounding, authentication, and Quiet Career OS rules still apply. A visual redesign must not weaken those contracts or present a planned integration as live.

### Product outcome

RDS Career Atlas is one guided career journey, not a directory of unrelated tools. A first-time user should not land on a dashboard containing every feature. After Google sign-in, the product guides the user through profile setup, a goal-specific diagnostic, and then opens a personalized workspace whose central object is a visual career map. The map, recommendations, activity, job matches, assistant, and calendar all reflect the same user-scoped profile and verified evidence.

### Canonical first-use journey

1. **Authenticated entry:** after sign-in, the server determines whether the account has completed the current onboarding version. Returning users go directly to their workspace. A first-time or incomplete user enters a focused setup flow; the full workspace navigation stays hidden.
2. **Resume-first profile input:** the user may upload a PDF/DOCX or explicitly continue without one. Once secure parsing is approved and implemented, the resume is parsed before the editable profile form opens. Every available structured field is carried forward into that form: education, fresher/experience status, employment history, internships, skills, projects, certifications, achievements, contact/profile details where appropriate, and any other supported evidence actually present in the resume. Missing or uncertain fields remain visibly incomplete instead of being invented. Until secure parsing is approved, this step remains metadata-only and says so.
3. **Review and complete current profile:** show one reviewable form containing the parsed/manual education, experience, internships, skills, projects, certifications, achievements, preferred work mode, current location, and up to five preferred locations. Auto-filled values are visibly marked as resume-extracted, remain fully editable, and are not persisted as reviewed profile facts until the user confirms the form. A user who skips resume starts with the same empty/manual form. Skill and location fields use accessible suggestions plus an `Other`/free-text path; suggestions never become unverified factual claims. Career goal is chosen only after the current profile is reviewed. `preparation_focus` is not asked because assessment derives the relevant direction and gaps.
4. **Choose how to set the goal:** present two equal paths after profile completion:
   - **I know my goal:** enter/select target roles and optional target companies using editable suggestions plus an `Other` path, then take a goal-specific diagnostic.
   - **Help me discover suitable careers:** take an adaptive discovery assessment first; the product then recommends career paths and job-role families for review. Nothing is saved as the user's goal until the user explicitly selects and confirms one recommendation.
5. **Adaptive assessment:** ask 5-10 questions. In discovery mode, questions derive from reviewed education, experience, internships, skills, projects and resume evidence, and explore aptitude, problem-solving, domain interest, working preferences and demonstrated experience without assuming a target. In known-goal mode, questions additionally use the selected role/company evidence and may cover coding, DSA, SQL/domain knowledge, reasoning, behavioral and resume/project scenarios. The next question may adapt to prior answers, but the session remains within 5-10 total questions; it never grows merely to punish a weak answer.
6. **Assessment and career recommendations:** return evidence-linked dimension feedback and a transparent diagnostic coverage score. Discovery mode also returns a small ranked set of plausible career paths and job-role families, with profile/test evidence for each match, missing requirements, current demand evidence, market/source freshness and limitations. Current-market claims must come from recently verified supplied sources, never from model memory alone. Never describe a result as hiring probability, selection probability, guaranteed aptitude or a guarantee of job readiness. Show strengths, gaps, why each suggestion exists, and the next recommended action.
7. **Goal confirmation and workspace reveal:** the user reviews a recommendation, may compare alternatives or choose `Other`, and explicitly confirms the career goal. Only then does the server persist it as the active goal and construct the career map. After a valid assessment and confirmed goal, open the full workspace with accessible visual/list parity, current stage, target outcome, prioritized steps, persisted-evidence progress, and one clear next action.

If the user skips a resume, setup and diagnostic still work from manually entered profile evidence. If parsing fails, the original file is not treated as parsed and the user may retry, replace it, or continue manually. If the user skips or abandons required profile fields, the server-owned onboarding state resumes at the first incomplete step on the next visit.

### Profile lifecycle

The Profile destination always offers **Edit profile**. Editing reopens the same reviewed multi-step form with current values prefilled; changes remain a draft until the user reviews and confirms them. Existing reviewed data stays active if the edit is cancelled, and a failed save never partially replaces it.

Profile also offers two clearly different destructive actions:

- **Delete career profile:** deletes resume metadata and extraction drafts, reviewed profile sections, targets/preferences, diagnostic attempts and derived career-map/recommendation state that cannot remain truthful without that profile. It preserves the Google-linked account and active authentication identity, resets the current onboarding version to its first step, and routes the user into fresh setup. Before deletion, the UI lists the categories that will be removed, requires an explicit typed confirmation plus a final destructive action, and gives a clear success/failure result. The deletion is one server transaction and is user-scoped; partial deletion is not allowed.
- **Delete account:** the existing full-erasure action deletes the account, sessions and every user-owned record. It remains visually and verbally distinct from deleting only the career profile.

Neither action claims that an external provider copy was deleted unless that provider deletion actually succeeded. Once real resume storage exists, Delete career profile must include the raw-file/provider deletion contract and fail loudly or report a recoverable pending-deletion state when external cleanup cannot complete.

### Authenticated information architecture

The permanent primary navigation is deliberately small:

- **Workspace:** career map, current progress, next action, recommendations, nearby/remote events, and recent activity.
- **Jobs:** verified openings ranked by evidence-based fit, with gaps, provenance, freshness, and direct official application links.
- **Calendar:** month/agenda views for saved events, learning plans, deadlines, and completion history.
- **Activity:** applications, registrations, completed learning, attended events, diagnostic attempts, and resume-update suggestions.
- **Profile:** identity, reviewed resume data, education, experience, skills, goals, companies, locations, preferences, privacy, and integrations.

The contextual career assistant is a collapsible right rail on desktop and a drawer on smaller screens. Onboarding, diagnostic, roadmap, sources, mail triage, and social drafts are flows or secondary destinations, not an eleven-item permanent navigation menu. Existing routes may remain during migration, but duplicate or obsolete entry points are removed only after their replacement and regression coverage exist.

### Workspace and career-map contract

The workspace is not a generic card grid. Its main panel is a responsive career map with nodes for `Now`, prioritized gaps, recommended actions, milestones, and `Target`. Each node has a status, evidence/reason, and a single action. The same data must render as an accessible ordered outline for keyboard and screen-reader users and as the mobile default; the graphic cannot be the only representation.

Progress changes only from persisted evidence: diagnostic attempts, completed development actions, saved/attended events, application activity, and reviewed profile updates. Recommendations are an extensible action model, not a fixed course/video list. Depending on the role and recorded gap, an action may be an exact YouTube video or playlist item, NPTEL/course module, LeetCode/Codeforces/CodeChef/HackerRank/GeeksforGeeks problem or contest, research paper, documentation/tutorial, coding lab, project exercise, mock interview, group-discussion practice room, communication exercise, certification, seminar, workshop, webinar, hackathon, competition, community session, or another evidence-backed activity required by that target. Each action names its type, exact title, direct canonical practice/resource link, verified source, reason for recommendation, expected outcome, and language/difficulty/duration where known. A recommendation without a verified actionable destination remains unavailable rather than becoming an invented placeholder.

Completing any development action may generate a reviewable suggestion to add a demonstrated skill, project, certification, achievement, or participation record to the profile/resume; it never edits a resume automatically. The action taxonomy must be extendable without a database migration or a UI redesign for every new type, while still validating common fields and rendering an honest fallback label for a new type.

Events are goal-related. Remote events may come from any location; in-person results default to the user's chosen radius (50 km, optionally 100 km) and current/preferred locations. When location accuracy is unavailable, the UI says distance is unknown instead of estimating it.

### Diagnostic integrity and scoring policy

The product asks users to answer in their own words and may show a non-punitive paste warning, elapsed-time context, or an integrity affirmation. It must not claim that an AI detector can reliably prove authorship, and it must not disable copy/paste globally: that is bypassable, harms accessibility, and would create false confidence. Diagnostic feedback evaluates the answer itself and records which rubric evidence was present or missing.

Coding answers use an editor appropriate to the question. Text and code remain user-controlled personal data. Questions and scoring rubrics must be versioned so a later attempt can be interpreted correctly. A score is accompanied by its dimensions, evidence, rubric version, and limitations.

Assessment has two explicit modes: `career_discovery` and `goal_diagnostic`. A discovery result is a decision aid, not a personality verdict. Each recommended path identifies which reviewed profile facts and answer evidence support it, which evidence is missing or contradictory, and which verified market sources support any current-demand statement. The model cannot silently convert a suggestion into the active goal. If live market context is unavailable or stale, the UI may show profile-fit suggestions but must label market analysis unavailable rather than imply recency.

### Grounded discovery and job matching

Internet discovery and model ranking are separate stages. A provider collects candidate jobs, companies, courses, videos, seminars, workshops, webinars, and hackathons; a provenance gate validates canonical URL, source, observed time, location/mode, and relevant factual fields; only then may the model rank or explain them.

Prefer official employer career pages and first-party event/course sources. Do not scrape LinkedIn, Indeed, or another service unless its terms and an approved API or collection method permit it. Aggregators may help discover an item but cannot be the sole evidence for hiring, salary, visa, deadline, or selection claims. Job match displays fit dimensions and missing evidence, never a fabricated universal percentage. A direct application link is shown only when its verified source supplies one.

### Assistant context and memory

The assistant should normally answer briefly and expand when the question requires it. Its trusted context may include the current reviewed profile, goal, diagnostic summary, career-map state, recent activity, saved opportunities/events, and explicitly selected conversation summaries. It must not receive raw provider credentials, unrelated mail, or the entire database.

Durable memory is application-managed, user-scoped data, not an implicit model capability. A future implementation stores bounded conversation summaries with timestamps, provenance, retention/deletion behavior, and a visible user control to clear them. Until that schema is approved, the existing bounded in-page context remains the only chat memory and must not be described as cross-session memory.

### Calendar, mail, and Google integration boundaries

The internal calendar holds events, learning plans, deadlines, and completion history. Only user-approved external events/deadlines are candidates for Google Calendar sync; private learning history remains internal by default. Calendar sync requires separate Google Calendar scopes, explicit consent, token storage/rotation/revocation, and a tested failure path.

Reading Gmail is a separate sensitive integration, not a consequence of Google sign-in. It requires participant approval, minimal Gmail scopes, Google verification/consent planning, encrypted server-side token storage, a retention policy, and a user-visible disconnect/delete control. Until then, pasted-message triage remains the honest supported path.

### Resume parsing and identity boundary

Real resume parsing is blocked until the participant approves file storage location, encryption, retention duration, deletion behavior, parser/provider, processing region, size/type limits, and whether raw files are retained after extraction. Parsing precedes the editable profile form: supported education, employment, internships, skills, projects, certifications, achievements, and other present evidence auto-fill their matching fields; absent or low-confidence values stay empty and are never inferred merely to complete the form. Each value retains extraction provenance and, where available, confidence/warning metadata until the user reviews it. Parsed name mismatch may show a warning and ask the user to confirm ownership; a matching name must not be called a verified identity. No extracted value becomes a reviewed profile fact until the user confirms or edits it. Resume data is never used for training without separate explicit consent and de-identification.

### Decisions that must not be faked

- No reliable binary `AI-generated` detector is available; use integrity UX and evidence-based assessment instead.
- No hiring/readiness probability is claimed. Scores describe diagnostic rubric coverage and tracked progress only.
- No web result becomes trusted merely because a model or search API returned it.
- No Gmail/Calendar permission is inferred from basic Google sign-in.
- No resume is parsed, stored, or sent to a provider before the resume-processing decision gate is approved.

### Incremental rebuild sequence

Each task below is one Mistral implementation turn. It updates this specification and both required roadmap sections, adds regression coverage, runs the full relevant verification, and stops. Later tasks cannot be used to bypass an earlier blocked prerequisite.

#### Task 14 - Guided entry and reduced workspace navigation

Create a server-owned versioned onboarding state, route first-time/incomplete users into a focused accessible setup shell, hide the full workspace navigation during setup, and reduce the permanent navigation to Workspace, Jobs, Calendar, Activity, and Profile. Preserve all existing routes and behavior behind secondary links during migration. No profile schema expansion, resume parsing, external call, or dashboard redesign yet.

#### Task 15 - Profile setup and editable suggestions

Build the multi-step profile form and persistence contract for education, fresher/experience status, employment, internships, skills, projects, certifications, achievements, role/goal, companies, work mode, current location, and up to five preferred locations. The form must accept future resume-extraction drafts with per-field provenance, render available extracted values as editable prefill, leave missing values empty/manual, and persist only the user's reviewed submission. Add local accessible suggestion catalogs with free-text escape hatches; do not call the internet or infer preparation focus. Include resume-skip, setup-resume, reviewed-field status, edit-with-cancel semantics, and the separate Delete career profile contract from Profile lifecycle.

#### Task 16 - Resume ingestion and reviewed extraction

Implemented under the participant-approved processing policy: PDF/DOCX only, at most 10 MB enforced while streaming, local server-side text extraction first (pypdf for PDF; stdlib ZIP/XML for DOCX under archive-safety caps), optional structured extraction only through the existing server-only private-H200 inference seam, no persistent raw resume (bounded temporary file deleted in a finally path), only the user-reviewed structured profile persisted, no training use, and career-profile/account deletion coverage. Implement secure upload, type/size validation, parsing into the Task 15 profile draft, auto-fill of every supported value actually present (including education, employment, internships, skills, projects, certifications, and achievements), explicit missing/uncertain states, review-before-save, ownership-warning language, raw-resume/extraction deletion through the Delete career profile flow, and failure recovery. Never label a name match as identity verification, invent a missing value, or use uploaded resumes for training by default. Implementation notes: the server-owned extraction draft (one unreviewed draft per user, 24 h expiry, superseded on replacement) stores only safe resume metadata, structured fields, and server-stamped per-field provenance/warnings — never raw bytes, raw text, or unrestricted provider output; the original filename is never used as a filesystem path and the stored metadata filename is sanitized; a process-local per-user rate limit bounds repeated parsing work. Processing-region disclosure and live-endpoint browser verification of the real H200 path remain required before that path is exercised against real resume text.

#### Task 17 - Adaptive diagnostic experience

Replace the fixed mock questionnaire with a two-mode typed 5-10-question flow: `career_discovery` after a reviewed profile when the user wants help choosing a goal, and `goal_diagnostic` when a target is already known. Add versioned question/rubric records, answer-dependent but bounded question selection, code/text answer modes, transparent dimension feedback, integrity affirmation, and a review/confirm step before a suggested career becomes the active goal. Discovery output ranks a small set of career paths/job-role families using profile and answer evidence; current-market claims require fresh verified supplied context and show source/freshness. Preserve accessibility and paste support; do not add an AI-authorship, aptitude-certainty or hiring-probability claim. Live generation is used only after the private endpoint passes manual validation for this schema.

#### Task 18 - Career-map workspace

Replace the generic dashboard grid with the responsive visual career map plus accessible outline, current stage, goal, evidence-linked gaps/actions, progress, recommendations, and one next action. The server derives map state from persisted profile, diagnostic, roadmap, and activity evidence. No decorative graph library or invented progress.

#### Task 19 - Grounded learning and event recommendations

Add an extensible reviewed-development-action contract and UI covering learning, practice, assessment, research, communication, event, competition, and other evidence-backed actions. Initial fixtures include exact course/video items, coding-platform problems or contests, a research paper, group-discussion/mock-interview practice, and goal-related events. Every item carries canonical provenance, a direct actionable link, action type, expected outcome, and gap-to-recommendation explanation, with language/difficulty/duration/mode/location filters when applicable. Add save/complete/attend/participate states without hard-coding the product to those initial types. Live discovery is blocked until its provider, budgets, provenance review, and terms are approved; fixtures remain explicitly mock.

**Implemented (Task 19).** The contract lives in `app/development_action_schemas.py`: a `DevelopmentAction` requires an exact title, its publisher, a source label, a canonical HTTPS destination, the expected outcome, and the recorded gap plus its explanation, so no item can exist without a source a person can open and check. The catalog is validated at import, so a malformed or invented item fails loudly instead of reaching a user. `app/services/development_actions.py` owns the taxonomy: each type declares its label and its own engagement vocabulary — learning and practice `saved → in_progress → completed`, events `saved → attending → attended`, contests and competitions `saved → participating → participated` — and a type the registry does not know still works with the default states and an honest `… (custom action type)` label, so a new type needs no migration, schema change, or UI redesign (the `development_action_engagements` table deliberately carries no CHECK constraint on `action_type` or `state`). States a type does not offer are a 422 naming the allowed ones. The reviewed fixture catalog holds ten verified public items across nine types (course, documentation, video, practice problem, contest, research paper, assessment, project, and an in-person event), each with a publisher, a canonical link verified before it was added, an expected outcome, and a gap explanation; live discovery is not implemented and every payload states why. `GET /api/development/actions` returns the catalog joined with the caller's own engagement rows plus whole-catalog filter facets (type, difficulty, language, mode, maximum estimated effort), rejecting an unknown facet value with a 422 rather than an empty list; `GET /api/development/actions/engaged` lists the user's tracked actions; `PUT`/`DELETE /api/development/actions/{id}/engagement` upsert and clear one record per (user, action). In-person items with no recorded venue say distance is unknown instead of estimating it. Engagement rows are user-scoped, removed by both Delete career profile and account deletion, and read identically in mock and live mode because the whole path is a local fixture read that never calls a provider. The `/actions` workspace route renders the catalog with filter controls, per-type state buttons, tracked-actions list, and the standing fixture and no-score disclosures; it is a secondary ("More tools") destination, not a sixth primary navigation entry.

#### Task 20 - Unified activity and resume-update suggestions

Turn Activity into a chronological history of diagnostic attempts, learning, event registrations/attendance, applications, and profile changes. Completed evidence may create a reviewable resume/profile update suggestion; nothing edits the user's record automatically.

**Implemented (Task 20).** `app/services/activity.py` derives both surfaces from persisted records only: diagnostic sessions (started and completed), legacy practice attempts, applications with their recorded status, saved events, roadmap actions (added and completed), tracked development-action engagement (saved plus each state change), and the reviewed-profile save. Entries carry a kind, a readable kind label, a title, a detail line, a UTC timestamp, the workflow that produced them, and the source title/URL copied from the stored record — nothing is inferred, and the list is sorted newest first with an explicit "showing newest N of M" note when capped. Profile-update suggestions come only from evidence the user finished (an action's own done-state — `completed`, `attended`, or `participated` — or a completed roadmap action): each names the finished item verbatim, the profile section it would belong to (`projects` for action type `project`, `achievements` otherwise), its evidence, its source, and why it exists. A value already present in the reviewed profile (normalised title or skill) produces no suggestion, rather than proposing something the user already recorded. Nothing writes to the profile: the only persisted state is the user's explicit dismissal (`profile_suggestion_dismissals`, migration v13), `POST /api/activity/suggestions/{id}/dismiss` refuses an id that does not describe current evidence (404) so no arbitrary string is stored, `DELETE` on the same path restores it, and the card links to the profile editor where accepting actually happens. Dismissals are user-scoped and removed by both Delete career profile and account deletion. `GET /api/activity` is a pure read that returns the same data in mock and live mode. The `/activity` route keeps the existing application tracker and adds the derived history and suggestion cards; an activity-read failure is reported in its own card and never blocks the tracker.

#### Task 21 - Contextual assistant and durable summaries

First implement the responsive assistant rail/drawer over the existing bounded active-session context. Durable summaries are a second, blocked sub-step requiring an approved schema, retention duration, deletion controls, and context budget. The server assembles only the minimum relevant trusted context for each request.

**Implemented (Task 21, rail and server-assembled context only).** `app/services/assistant.py` builds the trusted context for one request from the same derived career map the workspace renders — reviewed-profile summary (name, experience level, work mode, location, at most 15 skills), confirmed goal, the latest completed diagnostic's dimension levels, recorded evidence gaps, the one next action, and tracked progress counts — capped at 1,800 characters with an explicit `truncated` flag and a listed set of source keys. The block contains no URLs, so a reply can never cite something the user did not store, and the existing verbatim URL-grounding check stays meaningful. A new account gets an explicit "no reviewed profile, goal, or diagnostic evidence is on record" preamble plus its derived next step, and `available` reports candidate evidence rather than the always-derivable next action. `GET /api/assistant/context` returns exactly that block for disclosure; `POST /api/assistant/chat` accepts the conversation alone (strict schema: a client `source_context`, `user_id`, or any unknown field is a 422, a history with no user turn is a 422, at most 40 messages) and answers through the same `generate_chat` seam, so mock mode is deterministic and provider-free and unconfigured live mode is the same clear 502. No transcript is stored: durable summaries remain blocked behind the approved schema, retention duration, deletion controls, and context budget, and the UI says the conversation does not survive the page. The workspace layout mounts one collapsible rail (wide screens) that becomes a drawer with a backdrop below `lg`, with Escape closing it and focus returning to the toggle, a "Context used" disclosure naming the sources actually used with their character count, and the honest memory note.

#### Task 22 - Verified job discovery and evidence-based matching

Blocked until the approved source/provider strategy is named. It supplies both Task 17 career-discovery market context and fresh job candidates with provenance. Prefer official application pages and reviewed first-party/authoritative labor-market sources, then rank jobs against the confirmed goal, reviewed profile, assessment and tracked evidence. Show fit dimensions, gaps, freshness and official links; never invent demand claims/jobs or scrape a prohibited source.

#### Task 23 - Calendar workspace and optional Google sync

Build internal month/agenda/history views for events, learning plans, deadlines, and completions. Google Calendar sync and Gmail classification are separate blocked integrations requiring their own scopes, consent, token security, retention, disconnect, and revocation decisions.

**Implemented (Task 23, internal views only).** `app/services/calendar_workspace.py` derives one authenticated read (`GET /api/calendar/workspace?month=YYYY-MM`, default the current month) from records the user already stored: saved events, roadmap items, tracked development-action engagement, and completed diagnostic sessions. It returns the month grid (Monday-first, 42 cells, with padding days marked out of month), the events whose recorded `start` falls in that month, a chronological agenda of events still ahead, open learning plans, and a completion history (events already held, roadmap completions, tracked actions that reached their done state, finished diagnostics) sorted newest first — each entry carrying the workflow that produced it and the source title/URL copied from the stored record. Dates are never invented: an open action has `due: null` with the note "No due date recorded.", an unreadable stored start is listed under `unscheduled` with a note instead of being guessed onto a day, and upcoming/past is split against the current UTC time (stated in the payload). An impossible `month` is a 422, not an empty view. The payload states that Google Calendar sync is not connected and that `.ics` download is the only export. The `/calendar` route keeps the existing payload builder, `.ics` download, save, and two-step delete, and adds Month/Agenda/History toggles (`aria-pressed`), previous/next/jump-by-recorded-month navigation, an accessible month table, the learning-plan list, and the unscheduled notice; a workspace-read failure is reported in its own card and never blocks the editor. The whole path is a provider-free read that behaves identically in mock and live mode.

#### Task 24 - Consolidation and end-to-end product review

After Tasks 14-23, remove duplicate navigation and obsolete flows only where replacements are proven. Run complete keyboard, responsive, authorization, privacy, error-state, and real-endpoint verification. Revisit mail/social features only after the participant supplies their next user story.

**Implemented (Task 24).** Two entry points were retired because the rebuild replaced the flow they opened, and both routes stay reachable so old links and saved `next=` targets keep working: `/onboarding` (setup is server-owned since Task 14 — the workspace guard sends incomplete accounts there and the dashboard, profile, and diagnostic pages each link to it in context, so a permanent navigation entry was a second, redundant way in) and `/guidance` (Task 21's assistant rail is mounted on every workspace page with server-assembled trusted context and a "Context used" disclosure, where the retired page asked the user to paste the context themselves). `lib/navigation.ts` records each retirement with its replacement in `RETIRED_ENTRY_POINTS`, so the reason travels with the code instead of a bare deletion; `AppShell` gives neither an icon or a menu row. The remaining duplicate was a name, not a link: `/resume` was still labelled "Resume Diagnostic" although Task 16 moved resume ingestion into the setup flow and that page has hosted the adaptive diagnostic since Task 17, so the entry now reads "Adaptive Diagnostic" to match its own heading — the route path is unchanged, and the page keeps its upload-free diagnostic contract. A stale comment claiming the dashboard still rendered a route grid was removed with the grid it described. `__tests__/navigation.test.ts` pins the contract: the five primary destinations are exactly the specification's, no route is offered twice across both groups, no two destinations share a name, every offered href is a page that exists, and every workspace page is accounted for as offered, retired, or the setup flow. `appshell.test.tsx` adds keyboard parity for the "More tools" disclosure (Escape closes it and leaves it operable by keyboard), alongside the existing Escape-and-focus-return check for the mobile navigation.

Backend verification is new: `tests/test_task24.py` audits the routes the app actually registers rather than a hand-written list. Every `/api` route must either carry `get_current_user` or be declared in `PUBLIC_ROUTES` with a written reason, so a new endpoint cannot ship unprotected and a declared one cannot keep a stale reason; the public list must name routes that are still registered. An anonymous sweep calls every guarded route (path parameters filled with an id that cannot exist) and requires a 401 rather than a 200 or a 500. Each closed model route is exercised twice — without a session, where it must be a 401, and with one, where it must still answer 200 and must not mention a probe string stored in another record — so "closed to anonymous callers" and "the workflow still works" are separate, testable claims. Cross-user isolation is checked over all 25 parameterless reads (a record stored by one user never appears for another, and no read answers 5xx for an empty account), plus record-id addressing: another user's `PATCH`, `DELETE`, and `GET` by id are 404s and leave the owner's rows untouched. Error states are checked as well: an unknown path and a malformed JSON body return a JSON `detail` (404 and 422), a body carrying `user_id` is refused instead of trusted, and five routes answer 404 rather than 500 for an id that cannot exist. No response in the read surface echoes the session cookie. The review also closed the Task 1-13 sample surface. The seven stateless model routes — `POST /api/chat`, `/api/resume/diagnose`, `/api/jobs/match`, `/api/calendar`, `/api/mail/triage`, `/api/posts/draft`, `/api/roadmap/suggest` — now require a session. They read no stored record, so no data leaked through them, but in live mode an unauthenticated caller could spend provider budget. `PUBLIC_ROUTES` is therefore just the health probe, the OAuth handshake, and `GET /api/calendar/ics`, which stays public because it is a pure render of the caller's own query parameters: it reads no record and calls no provider, and keeping it open means a download link survives an expired session. Two tests pin the closure in both directions (401 without a session, 200 with one), and a third proves the `.ics` body is identical with and without a session. The fixtures now sign in through the gated mock seam (`signed_in_client`, `real_mode_client`, `live_client`, `make_client`), while the deliberately anonymous `client` fixture still backs every 401 assertion, so the difference between "this route must refuse" and "this route must work" lives in the fixtures rather than in prose.

### Completion definition

A task is complete only when its acceptance criteria pass, relevant automated checks pass, and the next task's prerequisites are visible in the roadmap. A polished UI is not evidence of authenticated security, real inference, live opportunity data, or production deployment; each integration earns that label only after its dedicated task and verification.
