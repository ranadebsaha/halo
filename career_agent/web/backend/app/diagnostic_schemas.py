"""Strict Task 17 adaptive-diagnostic request schemas.

Every request model forbids extra fields, so a `user_id` or any other identity
field in a request body is rejected with 422. The integrity affirmation is an
honest statement that the answers are the candidate's own work — it is NOT an
AI-authorship detection claim (no reliable detector exists; see PROJECT_SPEC).
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Literal

from pydantic import Field, field_validator, model_validator

from .record_schemas import StrictModel, _validate_https_url


class DiagnosticMode(str, Enum):
    CAREER_DISCOVERY = "career_discovery"
    GOAL_DIAGNOSTIC = "goal_diagnostic"


class MarketContext(StrictModel):
    """Optional candidate-supplied market context. Current-market claims may
    appear only when backed by this fresh, verified, supplied context, and the
    response always shows the source and its stated freshness."""

    source: str = Field(min_length=1, max_length=2048)
    as_of: str = Field(min_length=1, max_length=10)

    @field_validator("source")
    @classmethod
    def _source_must_be_https(cls, value: str) -> str:
        return _validate_https_url(value)

    @field_validator("as_of")
    @classmethod
    def _as_of_must_be_a_date(cls, value: str) -> str:
        try:
            date.fromisoformat(value.strip())
        except ValueError:
            raise ValueError("as_of must be an ISO date like 2026-12-08")
        return value.strip()


class DiagnosticStartRequest(StrictModel):
    """Start a diagnostic session. `goal_diagnostic` requires an existing
    target role; `career_discovery` must not carry one."""

    mode: DiagnosticMode
    target_role: str | None = Field(default=None, max_length=200)
    market_context: MarketContext | None = None

    @field_validator("target_role")
    @classmethod
    def _role_nonblank(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("target_role must not be blank")
        return value.strip() if value else value

    @model_validator(mode="after")
    def _mode_target_rules(self) -> "DiagnosticStartRequest":
        if self.mode == DiagnosticMode.GOAL_DIAGNOSTIC and not self.target_role:
            raise ValueError("goal_diagnostic requires an existing target_role")
        if self.mode == DiagnosticMode.CAREER_DISCOVERY and self.target_role:
            raise ValueError("career_discovery must not carry a target_role")
        return self


class DiagnosticAnswerSubmit(StrictModel):
    question_id: str = Field(min_length=1, max_length=50)
    answer: str = Field(min_length=1, max_length=8000)

    @field_validator("answer")
    @classmethod
    def _answer_nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("answer must not be blank")
        return value


class DiagnosticCompleteRequest(StrictModel):
    """The integrity affirmation must be an explicit boolean true. It records
    that the candidate affirms the answers are their own work; it makes no
    AI-authorship detection claim."""

    integrity_affirmed: Literal[True]


class DiagnosticConfirmGoal(StrictModel):
    """A suggested career path becomes the active goal only after explicit
    confirmation; `confirmed` must be a real JSON true."""

    path: str = Field(min_length=1, max_length=200)
    confirmed: Literal[True]

    @field_validator("path")
    @classmethod
    def _path_nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("path must not be blank")
        return value.strip()


# --- Live diagnostic questions (model output) ---


class ModelDiagnosticQuestion(StrictModel):
    prompt: str = Field(min_length=10, max_length=600)
    dimension: str = Field(min_length=1, max_length=100)
    answer_mode: Literal["text", "code"] = "text"


class DiagnosticQuestionsPayload(StrictModel):
    """Questions the model writes for one live session. Dimension keys are
    validated against the session rubric server-side; ids and order are
    assigned by the server, never by the model."""

    questions: list[ModelDiagnosticQuestion] = Field(min_length=5, max_length=8)


# --- Live diagnostic assessment (model output) ---


class ModelDimensionFeedback(StrictModel):
    """One dimension as assessed by the model from the recorded answers."""

    key: str = Field(min_length=1, max_length=100)
    level: Literal["evidenced", "partially_evidenced", "not_evidenced"]
    evidence: list[str] = Field(default_factory=list, max_length=4)


class ModelCareerPath(StrictModel):
    family: str = Field(min_length=1, max_length=200)
    why: list[str] = Field(min_length=1, max_length=6)
    evidence_gaps: list[str] = Field(default_factory=list, max_length=6)


class DiagnosticResultPayload(StrictModel):
    """What the model may return when completing a diagnostic in live mode:
    dimension feedback plus, for career_discovery, the ranked career paths.
    Families are validated against the known catalog server-side, dimension
    keys against the session's rubric, and evidence against the answers."""

    dimensions: list[ModelDimensionFeedback] = Field(min_length=1, max_length=20)
    career_paths: list[ModelCareerPath] = Field(default_factory=list, max_length=5)
