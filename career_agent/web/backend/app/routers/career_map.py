"""Task 18 career-map API: GET /api/career-map.

One authenticated, user-scoped read endpoint. The whole map state — current
stage, confirmed goal, evidence-linked gaps, actions, progress, grounded
recommendations, and the single next action — is derived server-side by
app/services/career_map.py from persisted records only. It never calls a
provider, so it behaves identically in mock and live mode; the response only
carries the honest mock flag for the UI badge.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from .. import config
from ..db.repository import Repository
from ..dependencies import get_current_user, get_repository
from ..services.career_map import build_career_map

router = APIRouter(prefix="/career-map", tags=["career-map"])


@router.get("")
def career_map(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return build_career_map(repo, user["id"], mock=config.mock_mode())
