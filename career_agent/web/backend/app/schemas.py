"""Strict typed request/response schemas shared by every endpoint."""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Literal

from pydantic import BaseModel, Field

NonEmptyStr = Annotated[str, Field(min_length=1)]


class Task(str, Enum):
    GUIDANCE = "career-guidance"
    RESUME = "resume-diagnostic"
    JOBS = "job-match"
    CALENDAR = "calendar"
    MAIL = "email-triage"
    POSTS = "social-drafts"


class MailStatus(str, Enum):
    APPLIED = "Applied"
    SHORTLISTED = "Shortlisted"
    CODING_TEST = "Coding Test"
    INTERVIEW = "Interview Scheduled"
    SELECTED = "Selected/Offer/Winner"
    REJECTED = "Rejected"


ACTIONABLE_STATUSES = {
    MailStatus.SHORTLISTED,
    MailStatus.CODING_TEST,
    MailStatus.INTERVIEW,
}


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    mock: bool


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1)


class ChatRequest(BaseModel):
    task: Task
    messages: list[ChatMessage] = Field(min_length=1)
    source_context: str = Field(min_length=1)


class ChatResponse(BaseModel):
    task: Task
    reply: str = Field(min_length=1)
    mock: bool


class ResumeDiagnoseRequest(BaseModel):
    resume_text: str = Field(min_length=1)
    target_role: str = Field(min_length=1)
    source_context: str = Field(min_length=1)


class ResumeDiagnoseResponse(BaseModel):
    questions: list[str] = Field(min_length=3, max_length=4)
    mock: bool


class SkillGap(BaseModel):
    skill: str = Field(min_length=1)
    evidence: str = Field(min_length=1)


class JobMatchRequest(BaseModel):
    resume_text: str = Field(min_length=1)
    target_role: str = Field(min_length=1)
    job_descriptions: list[str] = Field(min_length=1)
    source_context: str = Field(min_length=1)


class JobMatchResponse(BaseModel):
    gaps: list[SkillGap]
    resources: list[str] = Field(min_length=1)
    mock: bool


class CalendarEvent(BaseModel):
    title: str = Field(min_length=1)
    start: str = Field(min_length=1)
    end: str = Field(min_length=1)
    location: str = ""
    reminder_minutes: int = Field(default=1440, ge=0)
    url: str = ""
    notes: str = ""


class CalendarRequest(BaseModel):
    event: CalendarEvent
    source_context: str = Field(min_length=1)


class CalendarResponse(BaseModel):
    event: CalendarEvent
    ics_url: str
    mock: bool


class MailTriageRequest(BaseModel):
    message: str = Field(min_length=1)
    source_context: str = Field(min_length=1)


class MailTriageResponse(BaseModel):
    status: MailStatus
    evidence: list[str] = Field(min_length=1)
    checklist_48h: list[str] | None = None
    mock: bool


class PostsDraftRequest(BaseModel):
    status: Literal["Selected/Offer/Winner"]
    details: str = Field(min_length=1)
    source_context: str = Field(min_length=1)


class PostsDraftResponse(BaseModel):
    linkedin: str = Field(min_length=1)
    x: str = Field(min_length=1)
    mock: bool


# Typed payloads the live model must emit for each structured workflow. The
# routers validate model output against these before responding; the matching
# response models add the honest mock/live flag.


class ResumeDiagnosePayload(BaseModel):
    questions: list[NonEmptyStr] = Field(min_length=3, max_length=4)


class JobMatchPayload(BaseModel):
    gaps: list[SkillGap] = Field(min_length=1)
    resources: list[NonEmptyStr] = Field(min_length=1)


class MailTriagePayload(BaseModel):
    status: MailStatus
    evidence: list[NonEmptyStr] = Field(min_length=1)
    checklist_48h: list[NonEmptyStr] | None = None


class PostsDraftPayload(BaseModel):
    linkedin: NonEmptyStr
    x: NonEmptyStr


class RoadmapSuggestion(BaseModel):
    title: NonEmptyStr
    source_url: str = ""


class RoadmapSuggestPayload(BaseModel):
    suggestions: list[RoadmapSuggestion] = Field(min_length=1, max_length=6)


class RoadmapSuggestRequest(BaseModel):
    goal: NonEmptyStr
    target_role: str = ""
    source_context: NonEmptyStr


class RoadmapSuggestResponse(BaseModel):
    suggestions: list[RoadmapSuggestion]
    mock: bool
