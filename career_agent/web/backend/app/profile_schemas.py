"""Strict Task 15 profile schemas.

One typed profile-draft shape is shared by the autosaved draft, the final
submit, the review screen, and (in Task 16) a future server-generated resume
extraction draft. Request models deliberately contain NO provenance field:
the server stamps provenance itself, so a client cannot label arbitrary data
as trusted resume extraction (extra="forbid" rejects it with 422).
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from .record_schemas import StrictModel, _validate_https_url

WorkMode = Literal["On-site", "Hybrid", "Remote", "Flexible"]
ExperienceLevel = Literal["fresher", "experienced"]

MAX_LIST = 20
MAX_LOCATIONS = 5


def _normalize_text(value: str) -> str:
    return " ".join(value.split())


def _string_list(values: list[str], what: str, max_items: int) -> list[str]:
    if len(values) > max_items:
        raise ValueError(f"{what} allows at most {max_items} entries")
    normalized: list[str] = []
    seen: set[str] = set()
    for raw in values:
        value = _normalize_text(raw)
        if not value:
            raise ValueError(f"{what} entries must not be blank")
        key = value.casefold()
        if key in seen:
            raise ValueError(f"Duplicate {what} entry: {value!r}")
        seen.add(key)
        normalized.append(value)
    return normalized


def _year(value: str | None) -> str | None:
    if value is None:
        return None
    candidate = value.strip()
    if candidate and (len(candidate) != 4 or not candidate.isdigit()):
        raise ValueError("year must be a 4-digit year like 2024")
    return candidate or None


def _optional_https(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    return _validate_https_url(value)


class EducationEntry(StrictModel):
    institution: str = Field(min_length=1, max_length=200)
    degree: str | None = Field(default=None, max_length=200)
    branch: str | None = Field(default=None, max_length=200)
    start_year: str | None = None
    end_year: str | None = None
    grade: str | None = Field(default=None, max_length=50)

    _check_year = field_validator("start_year", "end_year")(_year)

    @field_validator("institution")
    @classmethod
    def _institution_nonblank(cls, value: str) -> str:
        return _normalize_text(value)


class ExperienceEntry(StrictModel):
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


class ProjectEntry(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    technologies: str | None = Field(default=None, max_length=500)
    url: str | None = None

    _check_url = field_validator("url")(_optional_https)

    @field_validator("title")
    @classmethod
    def _nonblank(cls, value: str) -> str:
        return _normalize_text(value)


class CertificationEntry(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    issuer: str | None = Field(default=None, max_length=200)
    issue_date: str | None = Field(default=None, max_length=20)
    url: str | None = None

    _check_url = field_validator("url")(_optional_https)

    @field_validator("title")
    @classmethod
    def _nonblank(cls, value: str) -> str:
        return _normalize_text(value)


class AchievementEntry(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    date: str | None = Field(default=None, max_length=20)
    url: str | None = None

    _check_url = field_validator("url")(_optional_https)

    @field_validator("title")
    @classmethod
    def _nonblank(cls, value: str) -> str:
        return _normalize_text(value)


class ProfileLink(StrictModel):
    """A contact/profile link (portfolio, GitHub, LinkedIn, credential, …)."""

    label: str = Field(min_length=1, max_length=100)
    url: str = Field(min_length=1, max_length=2048)

    _check_url = field_validator("url")(_optional_https)

    @field_validator("label")
    @classmethod
    def _nonblank(cls, value: str) -> str:
        return _normalize_text(value)


def _link_list(values: list[ProfileLink], max_items: int) -> list[ProfileLink]:
    if len(values) > max_items:
        raise ValueError(f"links allow at most {max_items} entries")
    seen: set[str] = set()
    for link in values:
        key = link.url.casefold()
        if key in seen:
            raise ValueError(f"Duplicate link URL: {link.url!r}")
        seen.add(key)
    return values


class ProfileDraft(StrictModel):
    """The full Task 15 profile draft. Used for draft autosave and final submit.

    Provenance is intentionally absent: every value here is user-entered until
    the server records the review; the Task 16 extraction draft is
    server-generated and typed separately.
    """

    full_name: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    experience_level: ExperienceLevel | None = None
    goal: str | None = Field(default=None, max_length=500)
    work_mode: WorkMode | None = None
    target_roles: list[str] = Field(default_factory=list, max_length=10)
    target_companies: list[str] = Field(default_factory=list, max_length=20)
    preferred_locations: list[str] = Field(default_factory=list, max_length=MAX_LOCATIONS)
    education: list[EducationEntry] = Field(default_factory=list, max_length=MAX_LIST)
    experience: list[ExperienceEntry] = Field(default_factory=list, max_length=MAX_LIST)
    skills: list[str] = Field(default_factory=list, max_length=50)
    projects: list[ProjectEntry] = Field(default_factory=list, max_length=MAX_LIST)
    certifications: list[CertificationEntry] = Field(default_factory=list, max_length=MAX_LIST)
    achievements: list[AchievementEntry] = Field(default_factory=list, max_length=MAX_LIST)
    links: list[ProfileLink] = Field(default_factory=list, max_length=10)

    _roles = field_validator("target_roles")(lambda v: _string_list(v, "target role", 10))
    _companies = field_validator("target_companies")(lambda v: _string_list(v, "target company", 20))
    _locations = field_validator("preferred_locations")(lambda v: _string_list(v, "preferred location", MAX_LOCATIONS))
    _skills = field_validator("skills")(lambda v: _string_list(v, "skill", 50))
    _links = field_validator("links")(lambda v: _link_list(v, 10))

    @field_validator("full_name", "location", "goal")
    @classmethod
    def _optional_normalized(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = _normalize_text(value)
        return normalized or None
