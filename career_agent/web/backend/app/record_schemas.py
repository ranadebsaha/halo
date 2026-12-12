"""Strict request/response schemas for the user-scoped records API.

Every request model forbids extra fields, so a `user_id` (or any other identity
field) in a request body is rejected with 422 instead of overriding the
server-resolved identity.
"""

from __future__ import annotations

from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from .schemas import MailStatus


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProfileUpdate(StrictModel):
    headline: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    goal: str | None = Field(default=None, max_length=500)
    work_mode: str | None = Field(default=None, max_length=100)
    preparation_focus: str | None = Field(default=None, max_length=500)


class OnboardingUpdate(StrictModel):
    answers: dict[str, str]


class OnboardingAdvance(StrictModel):
    """Advance request for the server-owned onboarding state. Strict: a body
    `user_id` or any unknown field is a 422, and `step` must be one of the
    current onboarding version's steps (pinned to ONBOARDING_STEPS by test)."""

    # Pinned to ONBOARDING_STEPS by tests/test_onboarding_state.py.
    step: Literal["resume", "details", "experience", "skills", "goal", "review"]


class OnboardingBack(StrictModel):
    """Explicit back transition; the server only allows it to an earlier step
    while onboarding is in progress."""

    # Pinned to ONBOARDING_STEPS by tests/test_onboarding_state.py.
    step: Literal["resume", "details", "experience", "skills", "goal", "review"]


class ResumeMetadataCreate(StrictModel):
    # Metadata only — raw resume content/files are never accepted or stored;
    # extra="forbid" rejects any "content"/"text" field outright (422).
    file_name: str = Field(min_length=1, max_length=255)
    file_type: str = Field(min_length=1, max_length=50)
    size_bytes: int = Field(gt=0, le=50 * 1024 * 1024)
    extraction_status: Literal["pending", "mock-extracted"] = "pending"


class TargetCreate(StrictModel):
    kind: Literal["role", "company"]
    value: str = Field(min_length=1, max_length=200)

    @field_validator("value")
    @classmethod
    def _value_must_be_nonempty_after_strip(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("value must not be blank")
        return stripped


class DiagnosticAttemptCreate(StrictModel):
    role: str = Field(min_length=1, max_length=200)
    answers: dict[str, str]

    @field_validator("role")
    @classmethod
    def _role_must_be_nonempty_after_strip(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("role must not be blank")
        return stripped

    @field_validator("answers")
    @classmethod
    def _answers_must_be_nonempty_strings(cls, value: dict[str, str]) -> dict[str, str]:
        if not value or len(value) > 10:
            raise ValueError("answers must contain between 1 and 10 entries")
        for key, val in value.items():
            if not key.strip() or not str(val).strip():
                raise ValueError("answer keys and values must not be blank")
        return value


class RoadmapItemCreate(StrictModel):
    """A roadmap item's provenance is a user-owned source record, never a bare URL."""

    title: str = Field(min_length=1, max_length=300)
    source_id: int = Field(ge=1)

    @field_validator("title")
    @classmethod
    def _title_must_be_nonempty_after_strip(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("title must not be blank")
        return stripped


class RoadmapItemUpdate(StrictModel):
    done: StrictBool  # only a real JSON boolean is a valid completion update


def _validate_https_url(value: str) -> str:
    """Sources are user-supplied references; only well-formed HTTPS URLs are stored."""
    candidate = value.strip()
    parsed = urlparse(candidate)
    if parsed.scheme != "https" or not parsed.netloc or any(c.isspace() for c in candidate):
        raise ValueError("url must be a well-formed HTTPS URL (https://…)")
    return candidate


class SourceCreate(StrictModel):
    kind: Literal["job", "event", "course", "video", "practice", "other"]
    title: str = Field(min_length=1, max_length=300)
    url: str = Field(min_length=1, max_length=2048)
    note: str = Field(default="", max_length=2000)

    @field_validator("title")
    @classmethod
    def _title_must_be_nonempty_after_strip(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("title must not be blank")
        return stripped

    @field_validator("url")
    @classmethod
    def _url_must_be_https(cls, value: str) -> str:
        return _validate_https_url(value)


class ApplicationCreate(StrictModel):
    title: str = Field(min_length=1, max_length=300)
    organization: str = Field(min_length=1, max_length=200)
    status: Literal["applied", "shortlisted", "coding-test", "interview", "selected", "rejected"]
    url: str = Field(default="", max_length=2048)
    date: str = Field(default="", max_length=20)


class ApplicationUpdate(StrictModel):
    """Tracker updates move the status; only a real status literal is accepted."""

    status: Literal["applied", "shortlisted", "coding-test", "interview", "selected", "rejected"]


class MailTriageRecordCreate(StrictModel):
    status: MailStatus
    evidence: list[str] = Field(min_length=1)
    message_ref: str = Field(default="", max_length=500)


class SocialDraftCreate(StrictModel):
    platform: Literal["linkedin", "x"]
    content: str = Field(min_length=1, max_length=5000)


class CareerProfileDelete(StrictModel):
    """Delete career profile requires the exact typed confirmation. A body
    `user_id` or any unknown field is a 422 via extra="forbid"."""

    confirmation: Literal["DELETE MY CAREER PROFILE"]


class MockSignIn(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=254)

    @field_validator("email")
    @classmethod
    def _email_must_look_like_an_email(cls, value: str) -> str:
        if "@" not in value or value.startswith("@") or value.endswith("@"):
            raise ValueError("email must be a simple local mock address like candidate@example.com")
        return value


class OpportunityCreate(StrictModel):
    title: str = Field(min_length=1, max_length=300)
    organization: str = Field(default="", max_length=200)
    kind: Literal["job", "hackathon", "seminar", "workshop", "other"] = "other"
    status: Literal["open", "applied", "closed"] = "open"
    url: str = Field(default="", max_length=2048)
    date: str = Field(default="", max_length=20)
    note: str = Field(default="", max_length=2000)
    source_id: int | None = Field(default=None, ge=1)


class EventCreate(StrictModel):
    title: str = Field(min_length=1, max_length=300)
    start: str = Field(min_length=1, max_length=40)
    end: str = Field(min_length=1, max_length=40)
    location: str = Field(default="", max_length=300)
    url: str = Field(default="", max_length=2048)
    reminder_minutes: int = Field(default=1440, ge=0, le=10080)
    source_id: int | None = Field(default=None, ge=1)
