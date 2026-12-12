"""Server-owned onboarding state API (Task 14).

GET /api/onboarding/state returns the authenticated user's persisted onboarding
state (created lazily at the current version on first read). POST
/api/onboarding/advance marks the named step complete; the server validates the
transition against the persisted state and rejects invalid or out-of-order jumps
with 409 — the browser never decides whether onboarding is complete.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from ..db.repository import Repository
from ..dependencies import get_current_user, get_repository
from ..record_schemas import OnboardingAdvance, OnboardingBack
from ..services.onboarding import (
    OnboardingTransitionError,
    advance,
    initial_fields,
    normalize_state,
    regress,
)

router = APIRouter(prefix="/onboarding", tags=["onboarding"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _current_state(repo: Repository, user_id: int) -> dict:
    """Persisted state at the current version, lazily initialized on first read."""
    row = repo.get_onboarding_state(user_id)
    if row is None or row["version"] != initial_fields()["version"]:
        fields = initial_fields()
        row = repo.put_onboarding_state(user_id, fields["version"], fields["step"], fields["status"], fields["completed_at"])
    return normalize_state(row)


@router.get("/state")
def get_state(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return _current_state(repo, user["id"])


@router.post("/advance")
def post_advance(body: OnboardingAdvance, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    state = _current_state(repo, user["id"])
    try:
        updated = advance(state, body.step, _now())
    except OnboardingTransitionError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    row = repo.put_onboarding_state(user["id"], updated["version"], updated["step"], updated["status"], updated["completed_at"])
    return normalize_state(row)


@router.post("/back")
def post_back(body: OnboardingBack, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    state = _current_state(repo, user["id"])
    try:
        updated = regress(state, body.step)
    except OnboardingTransitionError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    row = repo.put_onboarding_state(user["id"], updated["version"], updated["step"], updated["status"], updated["completed_at"])
    return normalize_state(row)
