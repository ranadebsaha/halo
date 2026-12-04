# Goal-First AI Career & Opportunity Agent

## Competition

White Circle Halo Post-Training Competition. Cutoff: Dec 13, 11:59 PM PT / Dec 14, 1:29 PM IST. All training uses `whitehalo==1.3.0`.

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

Tavily, Firecrawl, and `yt-dlp` collect sources. Nebius Token Factory is the primary OpenAI-compatible generation endpoint, with Baseten and OpenRouter fallbacks. WhiteCircle US-region GRPO reward, Modal and Hugging Face support training and hosting, and Lovable hosts the final web app and Gmail Refresh Updates UI. Credentials remain in `.env` and are never logged.

## Data guarantees

The corpus has an 85% train / 15% evaluation split with no URL or title overlap. Generated responses may cite only material in their row's prompt context. `career_agent/data/` is ignored by Git; datasets go to Hugging Face and files over 10 MB are never committed.
