"""Task 16 resume-extraction schemas.

`ResumeExtractionPayload` is the strict schema the private model must emit when
structured-extracting a resume; `parse_resume_extraction` validates model output
against it. Unlike the source-grounded workflows, extraction URLs come from the
resume itself, so every URL field is HTTPS-validated in the schema instead of
grounded against a source context. Nothing here accepts provenance from a client:
the server stamps provenance onto the stored draft itself.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from .profile_schemas import (
    AchievementEntry,
    CertificationEntry,
    EducationEntry,
    ExperienceEntry,
    ProjectEntry,
    _normalize_text,
    _optional_https,
    _year,
)
from .record_schemas import StrictModel

SCHEMA_VERSION = "resume-extraction-v1"

MAX_NOTE = 300


class _Warn(StrictModel):
    """A field/entry the extractor is not sure about carries a short note; the
    server surfaces it as an 'uncertain' warning. The value itself is still only
    what the text explicitly states."""

    note: str | None = Field(default=None, max_length=MAX_NOTE)

    @field_validator("note")
    @classmethod
    def _normalize_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = _normalize_text(value)
        return normalized or None


class ExtractedLink(_Warn):
    label: str = Field(min_length=1, max_length=100)
    url: str = Field(min_length=1, max_length=2048)

    _check_url = field_validator("url")(_optional_https)

    @field_validator("label")
    @classmethod
    def _nonblank(cls, value: str) -> str:
        return _normalize_text(value)


class ExtractedEducation(_Warn):
    institution: str = Field(min_length=1, max_length=200)
    degree: str | None = Field(default=None, max_length=200)
    branch: str | None = Field(default=None, max_length=200)
    start_year: str | None = None
    end_year: str | None = None
    grade: str | None = Field(default=None, max_length=50)

    _check_year = field_validator("start_year", "end_year")(_year)

    @field_validator("institution")
    @classmethod
    def _nonblank(cls, value: str) -> str:
        return _normalize_text(value)


class ExtractedExperience(_Warn):
    kind: Literal["employment", "internship"]
    organization: str = Field(min_length=1, max_length=200)
    role: str = Field(min_length=1, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    start_date: str | None = Field(default=None, max_length=20)
    end_date: str | None = Field(default=None, max_length=20)
    is_current: bool = False
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("organization", "role")
    @classmethod
    def _nonblank(cls, value: str) -> str:
        return _normalize_text(value)


class ExtractedProject(_Warn):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    technologies: str | None = Field(default=None, max_length=500)
    url: str | None = None

    _check_url = field_validator("url")(_optional_https)

    @field_validator("title")
    @classmethod
    def _nonblank(cls, value: str) -> str:
        return _normalize_text(value)


class ExtractedCertification(_Warn):
    title: str = Field(min_length=1, max_length=200)
    issuer: str | None = Field(default=None, max_length=200)
    issue_date: str | None = Field(default=None, max_length=20)
    url: str | None = None

    _check_url = field_validator("url")(_optional_https)

    @field_validator("title")
    @classmethod
    def _nonblank(cls, value: str) -> str:
        return _normalize_text(value)


class ExtractedAchievement(_Warn):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    date: str | None = Field(default=None, max_length=20)
    url: str | None = None

    _check_url = field_validator("url")(_optional_https)

    @field_validator("title")
    @classmethod
    def _nonblank(cls, value: str) -> str:
        return _normalize_text(value)


def _dedupe_skills(values: list[str], max_items: int = 50) -> list[str]:
    """Deduplicate normalized skills without merging different records."""
    if len(values) > max_items:
        raise ValueError(f"skills allow at most {max_items} entries")
    normalized: list[str] = []
    seen: set[str] = set()
    for raw in values:
        value = _normalize_text(raw)
        if not value:
            continue
        key = value.casefold()
        if key in seen:
            continue
        seen.add(key)
        normalized.append(value)
    return normalized


class ResumeExtractionPayload(StrictModel):
    """What the model may return for a resume. Every field is optional: a value
    absent from the resume stays empty and is never inferred."""

    full_name: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    experience_level: Literal["fresher", "experienced"] | None = None
    links: list[ExtractedLink] = Field(default_factory=list, max_length=10)
    education: list[ExtractedEducation] = Field(default_factory=list, max_length=20)
    experience: list[ExtractedExperience] = Field(default_factory=list, max_length=20)
    skills: list[str] = Field(default_factory=list, max_length=50)
    projects: list[ExtractedProject] = Field(default_factory=list, max_length=20)
    certifications: list[ExtractedCertification] = Field(default_factory=list, max_length=20)
    achievements: list[ExtractedAchievement] = Field(default_factory=list, max_length=20)

    _skills = field_validator("skills")(_dedupe_skills)

    @field_validator("full_name", "location")
    @classmethod
    def _optional_normalized(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = _normalize_text(value)
        return normalized or None


# Re-exported so the extraction service can reuse the reviewed-entry shapes when
# mapping a validated payload into the stored draft.
__all__ = [
    "SCHEMA_VERSION",
    "ResumeExtractionPayload",
    "ExtractedLink",
    "ExtractedEducation",
    "ExtractedExperience",
    "ExtractedProject",
    "ExtractedCertification",
    "ExtractedAchievement",
    "EducationEntry",
    "ExperienceEntry",
    "ProjectEntry",
    "CertificationEntry",
    "AchievementEntry",
]
