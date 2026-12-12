from fastapi import APIRouter

from .. import config, mock_data
from ..schemas import RoadmapSuggestRequest, RoadmapSuggestResponse
from ..services.inference import generate_roadmap_suggestions

router = APIRouter(prefix="/roadmap", tags=["roadmap"])


@router.post("/suggest", response_model=RoadmapSuggestResponse)
def suggest(request: RoadmapSuggestRequest) -> RoadmapSuggestResponse:
    if config.mock_mode():
        return mock_data.mock_roadmap_suggest(mock=True)
    suggestions = generate_roadmap_suggestions(request.goal, request.target_role, request.source_context)
    return RoadmapSuggestResponse(suggestions=suggestions, mock=False)
