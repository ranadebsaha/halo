"""Task 15/16 profile lifecycle API.

GET /api/profile returns the assembled reviewed profile (server-stamped
provenance). GET/PUT /api/profile/draft autosave the typed draft.
POST /api/profile/submit is the single final confirmation: it validates the
strict draft schema, persists the whole profile atomically in one transaction,
and completes the server-owned onboarding version through the state machine.
DELETE /api/profile/career is the separate Delete career profile action: exact
typed confirmation, one transaction, onboarding reset to the first step; the
account, session, and OAuth identity are preserved. Delete account remains the
separate full-erasure DELETE /api/records/me.
All routes resolve ownership from the session cookie only; request bodies
forbid user_id and any provenance field.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from ..db.repository import Repository
from ..dependencies import get_current_user, get_repository
from ..profile_schemas import ProfileDraft
from ..record_schemas import CareerProfileDelete
from ..services.onboarding import advance_to_completed, initial_fields, normalize_state

router = APIRouter(prefix="/profile", tags=["profile"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.get("")
def get_profile(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.get_reviewed_profile(user["id"])


@router.get("/draft")
def get_draft(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.get_profile_draft(user["id"])


@router.put("/draft")
def put_draft(body: ProfileDraft, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.put_profile_draft(user["id"], body.model_dump())


@router.post("/submit")
def post_submit(body: ProfileDraft, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    state_row = repo.get_onboarding_state(user["id"])
    state = normalize_state(state_row) if state_row else normalize_state(
        repo.put_onboarding_state(user["id"], **initial_fields())
    )
    completed = advance_to_completed(state, _now())
    return repo.submit_profile(user["id"], body.model_dump(), completed)


@router.delete("/career")
def delete_career_profile(body: CareerProfileDelete, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    """Delete career profile: one user-scoped transaction. The response is only
    returned after the transaction commits; on failure everything rolls back."""
    try:
        counts = repo.delete_career_profile(user["id"])
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Career profile deletion failed and was rolled back; nothing was deleted.",
        ) from error
    state = repo.get_onboarding_state(user["id"])
    return {"deleted": counts, "onboarding": normalize_state(state) if state else None}
