"""Deterministic mock fixtures returned while mock mode is enabled."""

from __future__ import annotations

import re

from .resume_schemas import ExtractedLink, ResumeExtractionPayload
from .schemas import (
    ACTIONABLE_STATUSES,
    ChatResponse,
    JobMatchResponse,
    MailStatus,
    MailTriageResponse,
    PostsDraftResponse,
    ResumeDiagnoseResponse,
    RoadmapSuggestion,
    RoadmapSuggestResponse,
    SkillGap,
    Task,
)

MOCK_CHAT_REPLIES: dict[Task, str] = {
    Task.GUIDANCE: (
        "Mock guidance: based only on the supplied source context, target the roles listed there "
        "and close the gaps with the referenced playlists and NPTEL modules before applying."
    ),
    Task.RESUME: (
        "Mock diagnostic: the resume matches the target role on communication but the supplied "
        "context shows gaps in the required tooling; answer the numbered questions to proceed."
    ),
    Task.JOBS: (
        "Mock match: the supplied job descriptions require skills not evidenced in the resume; "
        "see the gap list for the exact items."
    ),
    Task.CALENDAR: (
        "Mock calendar: emit the JSON payload with title, start, end, location, "
        "reminder_minutes, url, and notes for the event in the source context."
    ),
    Task.MAIL: (
        "Mock triage: classify the message into one of the six statuses and attach the 48-hour "
        "checklist when the status is actionable."
    ),
    Task.POSTS: "Mock drafts: produce clearly distinct LinkedIn and X posts for the selection.",
}

MOCK_RESUME_QUESTIONS = [
    "Scenario 1: a deadline moved up — how do you re-plan your week against the target role's expectations?",
    "Scenario 2: a teammate's code blocks your task — what do you do first, and why?",
    "Scenario 3: you must learn a tool from the supplied playlist in two days — what is your plan?",
    "Scenario 4: an interviewer asks about a project not on your resume — how do you answer honestly?",
]

MOCK_JOB_MATCH = JobMatchResponse(
    gaps=[
        SkillGap(skill="Data structures and algorithms", evidence="Required by the supplied job description; not evidenced in the resume."),
        SkillGap(skill="Version control collaboration", evidence="The supplied JD lists team workflows; the resume shows only solo projects."),
    ],
    resources=[
        "Supplied playlist video index 3: 'Arrays and two-pointer patterns' (URL from source context).",
        "Supplied NPTEL module on algorithms (course facts from source context only).",
    ],
    mock=True,
)

# Deterministic 48-hour preparation checklist attached to actionable mail statuses.
CHECKLIST_48H = [
    "Re-read the supplied job description and your resume bullets.",
    "Prepare three STAR stories from supplied project context.",
    "Run one timed mock DSA question from the supplied practice source.",
    "Confirm the meeting link and time zone.",
]

# Keyword rules for the deterministic mock classifier, checked in priority order.
# Each rule names the status it maps to and the keywords that trigger it; the
# matched keywords become the evidence, so the mock never invents facts.
MAIL_KEYWORD_RULES: list[tuple[MailStatus, tuple[str, ...]]] = [
    (MailStatus.INTERVIEW, ("interview",)),
    (MailStatus.CODING_TEST, ("coding test", "assessment")),
    (MailStatus.SHORTLISTED, ("shortlist",)),
    (MailStatus.REJECTED, ("reject",)),
    (MailStatus.SELECTED, ("selected", "offer", "winner", "congratulations")),
]

MOCK_POSTS = PostsDraftResponse(
    linkedin=(
        "Mock LinkedIn draft: excited to share that I've been selected for the graduate role "
        "described in the supplied context. Grateful to the organizers — details in the post."
    ),
    x=(
        "Mock X draft: selected for the graduate role! Short version: prepare, practice, apply. "
        "Full details in the linked post."
    ),
    mock=True,
)


def mock_chat_reply(task: Task) -> str:
    return MOCK_CHAT_REPLIES[task]


def mock_chat_response(task: Task, mock: bool) -> ChatResponse:
    return ChatResponse(task=task, reply=mock_chat_reply(task), mock=mock)


def mock_resume_diagnose(mock: bool) -> ResumeDiagnoseResponse:
    return ResumeDiagnoseResponse(questions=list(MOCK_RESUME_QUESTIONS), mock=mock)


def mock_job_match(mock: bool) -> JobMatchResponse:
    return MOCK_JOB_MATCH.model_copy(update={"mock": mock})


def mock_mail_triage(message: str, mock: bool) -> MailTriageResponse:
    """Deterministic local classification: keyword rules over the pasted message.

    Mock mode never contacts a model; the status comes only from keywords the
    candidate's message actually contains, and the 48-hour checklist is attached
    exactly to the actionable statuses.
    """
    lowered = message.lower()
    for status, keywords in MAIL_KEYWORD_RULES:
        matched = [kw for kw in keywords if kw in lowered]
        if matched:
            evidence = [f"Message contains {', '.join(repr(kw) for kw in matched)}."]
            checklist = list(CHECKLIST_48H) if status in ACTIONABLE_STATUSES else None
            return MailTriageResponse(status=status, evidence=evidence, checklist_48h=checklist, mock=mock)
    return MailTriageResponse(
        status=MailStatus.APPLIED,
        evidence=["No actionable keyword found; defaulting to Applied."],
        checklist_48h=None,
        mock=mock,
    )


def mock_posts(mock: bool) -> PostsDraftResponse:
    return MOCK_POSTS.model_copy(update={"mock": mock})


MOCK_ROADMAP_SUGGESTIONS = RoadmapSuggestResponse(
    suggestions=[
        RoadmapSuggestion(
            title="Mock suggestion: work through the supplied playlist videos in index order.",
            source_url="",
        ),
        RoadmapSuggestion(
            title="Mock suggestion: complete the supplied NPTEL module material named in the source context.",
            source_url="",
        ),
    ],
    mock=True,
)


def mock_roadmap_suggest(mock: bool) -> RoadmapSuggestResponse:
    return MOCK_ROADMAP_SUGGESTIONS.model_copy(update={"mock": mock})


_URL_LINE_RE = re.compile(r"https://[^\s\"'<>)\]]+", re.IGNORECASE)


def mock_resume_extraction(resume_text: str) -> ResumeExtractionPayload:
    """Deterministic local mock extraction (mock mode only; never contacts a
    provider). Only evidence literally present in the text is mapped; anything
    absent stays empty. The response is always marked mock."""
    lines = [line.strip() for line in resume_text.splitlines() if line.strip()]
    full_name = lines[0][:200] if lines else None
    location = None
    skills: list[str] = []
    links: list[ExtractedLink] = []
    experience_level = None
    for line in lines[1:]:
        low = line.lower()
        if low.startswith(("location", "based in", "address")):
            location = line.split(":", 1)[1].strip()[:200] if ":" in line else line[:200]
        elif low.startswith("skills") and ":" in line:
            skills = [s.strip() for s in line.split(":", 1)[1].split(",") if s.strip()][:50]
        if "fresher" in low or "final year" in low or "final-year" in low:
            experience_level = "fresher"
    for match in _URL_LINE_RE.finditer(resume_text):
        url = match.group(0).rstrip(".,;:")
        host = url.split("/")[2].lower() if url.count("/") >= 3 else ""
        if "github.com" in host:
            links.append(ExtractedLink(label="GitHub", url=url))
        elif "linkedin.com" in host:
            links.append(ExtractedLink(label="LinkedIn", url=url))
        elif links or "portfolio" in host:
            links.append(ExtractedLink(label="Portfolio", url=url))
    return ResumeExtractionPayload(
        full_name=full_name,
        location=location or None,
        experience_level=experience_level,
        links=links[:10],
        skills=skills,
    )
