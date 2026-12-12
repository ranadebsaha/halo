"""Task 20 unified activity API.

`GET /api/activity` is one authenticated, user-scoped read that returns the
chronological history derived from the user's persisted records plus the
profile-update suggestions their own completed evidence justifies. It never
calls a provider, so mock and live mode return the same data.

Dismissing a suggestion records only the dismissal; there is deliberately no
endpoint that writes a suggestion into the profile — accepting one is the user
editing their profile in the profile editor.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from .. import config
from ..db.repository import Repository
from ..dependencies import get_current_user, get_repository
from ..services.activity import build_activity, suggestion_ids

router = APIRouter(prefix="/activity", tags=["activity"])


@router.get("")
def activity(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return build_activity(repo, user["id"], mock=config.mock_mode())


def _checked_suggestion(repo: Repository, user_id: int, suggestion_id: str) -> str:
    if not suggestion_id.strip() or len(suggestion_id) > 120:
        raise HTTPException(status_code=422, detail="suggestion_id must be a non-blank identifier.")
    if suggestion_id not in suggestion_ids(repo, user_id):
        # Fail loud: an id that does not describe current evidence is refused
        # rather than stored as an arbitrary dismissal.
        raise HTTPException(status_code=404, detail=f"Unknown profile suggestion: {suggestion_id!r}.")
    return suggestion_id


@router.post("/suggestions/{suggestion_id}/dismiss", status_code=201)
def dismiss_suggestion(
    suggestion_id: str, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)
):
    checked = _checked_suggestion(repo, user["id"], suggestion_id)
    return repo.dismiss_profile_suggestion(user["id"], checked)


@router.delete("/suggestions/{suggestion_id}/dismiss", status_code=204)
def restore_suggestion(
    suggestion_id: str, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)
):
    if not repo.restore_profile_suggestion(user["id"], suggestion_id):
        raise HTTPException(status_code=404, detail="That suggestion is not dismissed.")
