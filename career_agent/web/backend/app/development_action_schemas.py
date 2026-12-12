"""Task 19 contract for reviewed development actions.

A development action is any evidence-backed step a target role and a recorded
gap justify: a course, a video, a practice problem, a contest, an interview or
group-discussion session, a research paper, documentation, a project exercise,
an event, a competition, or another type added later. The catalog item schema
below is the contract every action must satisfy: an exact title, its publisher
and source label, a canonical HTTPS destination, the expected outcome, and the
recorded gap it addresses with an explanation.

The item type is a plain string validated against a registry in
app/services/development_actions.py, never a closed enum, so a new action type
needs no schema change, no migration, and no UI redesign.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

# StrictModel (extra="forbid") and the shared HTTPS check live in record_schemas:
# one contract for user-scoped request bodies, one URL rule.
from .record_schemas import StrictModel, _validate_https_url

ActionDifficulty = Literal["beginner", "intermediate", "advanced"]
ActionMode = Literal["online", "in-person"]


class DevelopmentAction(StrictModel):
    """One reviewed, actionable development action.

    Provenance is explicit and non-negotiable: `publisher`, `source_title`, and
    a canonical `url` are required, so no item can exist without a source a
    person can open and check.
    """

    id: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9][a-z0-9-]*$")
    action_type: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=300)
    publisher: str = Field(min_length=1, max_length=200)
    source_title: str = Field(min_length=1, max_length=300)
    url: str = Field(min_length=1, max_length=2048)
    expected_outcome: str = Field(min_length=1, max_length=600)
    gap: str = Field(min_length=1, max_length=60)
    gap_reason: str = Field(min_length=1, max_length=600)
    language: str = Field(min_length=1, max_length=40)
    difficulty: ActionDifficulty
    duration_minutes: int = Field(gt=0, le=60000)
    duration_note: str | None = Field(default=None, max_length=300)
    mode: ActionMode
    location: str | None = Field(default=None, max_length=200)

    @field_validator("url")
    @classmethod
    def _url_must_be_https(cls, value: str) -> str:
        return _validate_https_url(value)


class ActionEngagementUpdate(StrictModel):
    """Save/attend/participate update for one catalog action.

    `state` stays a plain string here because the states a type supports are
    declared by the action registry, not by this schema; the service rejects a
    state the action's type does not offer with a 422 naming the allowed ones.
    A body `user_id` or any unknown field is a 422 via extra="forbid".
    """

    state: str = Field(min_length=1, max_length=40)
    note: str = Field(default="", max_length=500)

    @field_validator("state")
    @classmethod
    def _state_must_be_nonempty_after_strip(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("state must not be blank")
        return stripped
