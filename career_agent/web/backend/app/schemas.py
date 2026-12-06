"""Strict typed request/response schemas shared by every endpoint."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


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
