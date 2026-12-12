"""Task 19 development-actions API.

Every route is authenticated and user-scoped through the session cookie. The
catalog itself is the reviewed local fixture set in
app/services/development_actions.py, so these routes never contact a provider:
live discovery stays unavailable and every payload says so. Engagement records
(save/attend/participate) are the user's own rows and are validated against the
action type's declared states, failing loud on a state the type does not offer.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from .. import config
from ..db.repository import Repository
from ..dependencies import get_current_user, get_repository
from ..development_action_schemas import ActionEngagementUpdate
from ..services.development_actions import (
    action_view,
    build_action_catalog,
    build_engaged_actions,
    check_state,
    find_action,
)

router = APIRouter(prefix="/development", tags=["development"])


def _checked_action(action_id: str):
    action = find_action(action_id)
    if action is None:
        raise HTTPException(status_code=404, detail=f"Unknown development action: {action_id!r}.")
    return action


@router.get("/actions")
def list_actions(
    action_type: str | None = None,
    difficulty: Literal["beginner", "intermediate", "advanced"] | None = None,
    language: str | None = None,
    mode: Literal["online", "in-person"] | None = None,
    max_duration_minutes: int | None = Query(default=None, ge=1, le=60000),
    user: dict = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
):
    """The reviewed catalog joined with this user's own engagement records.

    An action type or language the catalog does not hold is a 422 naming what it
    does hold, rather than a silently empty list.
    """
    payload = build_action_catalog(
        repo,
        user["id"],
        {
            "action_type": action_type,
            "difficulty": difficulty,
            "language": language,
            "mode": mode,
            "max_duration_minutes": max_duration_minutes,
        },
        mock=config.mock_mode(),
    )
    if action_type is not None:
        known = [facet["value"] for facet in payload["filters"]["action_types"]]
        if action_type not in known:
            raise HTTPException(
                status_code=422,
                detail=f"Unknown action type {action_type!r}; the catalog offers: {', '.join(known)}.",
            )
    if language is not None:
        known_languages = payload["filters"]["languages"]
        if language.lower() not in {value.lower() for value in known_languages}:
            raise HTTPException(
                status_code=422,
                detail=f"Unknown language {language!r}; the catalog offers: {', '.join(known_languages)}.",
            )
    return payload


@router.get("/actions/engaged")
def list_engaged_actions(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    """Only the actions this user saved, is attending, or participated in."""
    return {"actions": build_engaged_actions(repo, user["id"]), "mock": config.mock_mode()}


@router.put("/actions/{action_id}/engagement")
def put_action_engagement(
    action_id: str,
    body: ActionEngagementUpdate,
    user: dict = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
):
    """Upsert one engagement record; the response is the updated catalog item."""
    action = _checked_action(action_id)
    try:
        state = check_state(action.action_type, body.state)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    record = repo.upsert_action_engagement(
        user["id"], action.id, action.action_type, state, body.note.strip()
    )
    return action_view(action, record)


@router.delete("/actions/{action_id}/engagement", status_code=204)
def delete_action_engagement(
    action_id: str, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)
):
    _checked_action(action_id)
    if not repo.delete_action_engagement(user["id"], action_id):
        raise HTTPException(status_code=404, detail="No engagement record for this action.")
