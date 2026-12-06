# Goal-First AI Career & Opportunity Agent

## Competition

White Circle Halo Post-Training Competition. The competition rules are authoritative for the cutoff; the current upstream rule is Dec 10, 11:59 PM CET (10:59 PM UTC), so do not use the Dec 13 planning target for submission. All training uses `whitehalo==1.3.0`.

## Track and model

Primary: `ft-gemma` with `google/gemma-4-26B-A4B`. Backup only: `ft-hf` with `Qwen/Qwen3-8B`.

## Audience and objective

The agent helps freshers, tech and engineering graduates, and general graduates pursue concrete career goals using only evidence supplied in its conversation context.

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

Before a live 600-row generation run, the offline pipeline preflight must pass: the plan must be exactly 600 rows split 510 train / 90 evaluation, at least 25 reviewed source records must be validated, both raw corpus splits must cover job/event/YouTube/NPTEL/DSA categories without overlap, and the recipes must use fresh optimizer state for incremental SFT and GRPO. The incremental SFT recipe is separate from the original Stage 1 config: it merges the existing Stage 1 adapter into ephemeral local base weights, then creates a new LoRA/optimizer/scheduler over the mixed old+new data. It never resumes the old trainer state.

Validation rejects known job-board/repost domains. Structurally valid search results still require primary-source review: company hiring, salary, visa, interview, deadline, and selection claims may come only from an official employer, university, government, or other reviewed first-party source. Aggregators never become training evidence merely because a search API returned them.

The live generation handoff is `python -m career_agent.pipeline.run generate`. It produces a new timestamped, isolated batch under `career_agent/.pipeline_runs/`, preserves the exact task allocation and split, and automatically runs the existing contamination checks. It may call the configured text-generation providers, but it never uploads to Hugging Face, starts SFT/GRPO, merges a model, or makes anything public. Human review and a versioned private-dataset step remain mandatory between generation and incremental SFT.

Live generation must report its active provider/model and durable progress. Each completed validated row is flushed immediately to its isolated batch, and a retry over that same batch resumes already written example IDs; a stalled silent run is not treated as productive work.

After generation, the dataset-preparation stage merges the original validated rows with the new batch and renames new example IDs deterministically to avoid collisions. It must pass combined contamination and split-isolation validation before a human reviews it or any private Hugging Face dataset revision is uploaded.

The prepared revision also contains `rl/grpo_train.jsonl`, made only from the combined SFT train split after assistant messages are removed. GRPO must consume this prompt-only file, never the full SFT conversations.

Private dataset upload is a separate explicit stage. It verifies the approved row counts, confirms the existing Hugging Face dataset repository is private, writes to a named revision branch, records the commit OID locally, and never starts training or publication. No credential is serialized or printed.

The first approved incremental revision is private `ranadebsaha/career-opportunity-agent-data@stage1-1-20261206-960x160`, commit `81ac150993df6aae05bd037c47f820a6da519be8`. It contains 960 SFT train rows, 160 held-out evaluation rows, and 960 prompt-only GRPO rows. Incremental SFT must pin this revision and initialize from a temporary merge of Stage 1 `checkpoint-72`; it must create a new LoRA, optimizer, scheduler, and output directory rather than restore old trainer state.

An HF dataset-repository volume is a directory of files, not a local Hugging Face `DatasetDict`. The SFT job bootstrap must therefore load the pinned `train.jsonl` and `eval.jsonl` as explicit `train` and `test` splits, verify their 960/160 counts, and write an ephemeral `save_to_disk` directory before Halo starts. It must not point Halo at the mounted repository root or re-split the curated evaluation rows with `test_size`.

Because incremental SFT trains a fresh LoRA over an ephemeral merge of the prior adapter, its saved `adapter_config.json` names that ephemeral merged directory as its base. The incremental adapter is therefore an intermediate checkpoint, not a standalone Hub artifact. Export must reconstruct the prior merge, merge the incremental adapter into it, persist the resulting full model, and verify that full model before evaluation or publication; editing the adapter's base path to the raw upstream model would silently omit the prior Stage 1 delta.

The first lossless Stage 1.1 export completed in HF Job `6b15aad2dccc34da945a8308`. It is a single 25,805,933,872-parameter Gemma 4 model with the Stage 1 and Stage 1.1 deltas folded into the same weights, stored privately as 11 full-model shards at `career-agent-gemma4-stage1-1-merged/`. It is usable as a standalone inference or fresh-GRPO initialization artifact, but it remains a candidate until deterministic task-level evaluation and a fresh Stage 1.1 WhiteCircle GRPO pass complete. The earlier Stage 1 GRPO checkpoint proves the topology and reward path only; it does not include the Stage 1.1 SFT update.

Real resumes, CVs, and biodata are sensitive personal data. They are never collected from friends, users, or the open web for training by default. They may be used only after explicit written consent for the stated training purpose, de-identification (name, contact details, addresses, identifiers, employer-sensitive facts, and free-text identifiers removed), a documented retention/deletion policy, and an isolated split that cannot enter evaluation. Public/licensed resume examples and controlled synthetic profiles are preferred. Resume-diagnostic improvements require targeted, rubric-scored four-turn examples and a held-out diagnostic suite; adding more unreviewed resumes alone is not an acceptable quality strategy.

## Private web product blueprint

### Product story

A candidate arrives at a trustworthy career workspace, signs in with Google, reviews a parsed resume, states a career goal, and receives a private workspace for grounded guidance. The product helps them set target roles and companies, answer scenario diagnostics, follow a small evidence-backed roadmap, track applications and events, triage recruiter messages, and draft separate LinkedIn and X updates after a genuine milestone. It must never invent an opportunity, resource, employer claim, score, or outcome.

The current web application is a private, local-first prototype. Its product brand is **RDS Career Atlas**. Local SQLite persistence, authenticated cookie-session boundaries, and deterministic structured fixtures are available; live model and email integrations are not. A Google OAuth Web client is configured in Google Cloud for local testing with the approved `http://localhost:8000/api/auth/google/callback` redirect URI and a participant test user. Its client credentials exist only in the git-ignored backend `.env`; OAuth implementation and browser verification remain pending. A task may improve the visual product without claiming that it has connected a live model, OAuth provider, database, or email provider before that integration exists and is tested.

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

### Completion definition

A task is complete only when its acceptance criteria pass, relevant automated checks pass, and the next task's prerequisites are visible in the roadmap. A polished UI is not evidence of authenticated security, real inference, live opportunity data, or production deployment; each integration earns that label only after its dedicated task and verification.
