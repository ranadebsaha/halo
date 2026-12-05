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

Tavily, Firecrawl, and `yt-dlp` collect sources. Nebius Token Factory is the primary OpenAI-compatible generation endpoint, with Baseten and OpenRouter fallbacks. The WhiteCircle US-region reward environment is `5c5e3dcd-d703-4912-9bc4-aeba45c667c9`; Hugging Face supports private dataset/model storage and Lovable hosts the final web app and Gmail Refresh Updates UI. Credentials remain in `.env` and are never logged.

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
