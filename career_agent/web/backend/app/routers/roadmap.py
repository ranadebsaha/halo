from fastapi import APIRouter, Depends

from .. import config, mock_data
from ..dependencies import get_current_user
from ..schemas import RoadmapSuggestRequest, RoadmapSuggestResponse
from ..services.inference import generate_roadmap_suggestions

router = APIRouter(prefix="/roadmap", tags=["roadmap"])


# A session is required even though the route reads no stored record: in live
# mode it spends provider budget (Task 24). Saved roadmap items live under
# /api/records/roadmap.
@router.post("/suggest", response_model=RoadmapSuggestResponse)
def suggest(request: RoadmapSuggestRequest, user: dict = Depends(get_current_user)) -> RoadmapSuggestResponse:
    if config.mock_mode():
        return mock_data.mock_roadmap_suggest(mock=True)
    suggestions = generate_roadmap_suggestions(request.goal, request.target_role, request.source_context)
    return RoadmapSuggestResponse(suggestions=suggestions, mock=False)
