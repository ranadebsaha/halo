from fastapi import APIRouter

from .. import config, mock_data
from ..schemas import PostsDraftRequest, PostsDraftResponse
from ..services.inference import generate_posts

router = APIRouter(prefix="/posts", tags=["posts"])


@router.post("/draft", response_model=PostsDraftResponse)
def draft(request: PostsDraftRequest) -> PostsDraftResponse:
    if config.mock_mode():
        return mock_data.mock_posts(mock=True)
    payload = generate_posts(request.status, request.details, request.source_context)
    return PostsDraftResponse(linkedin=payload.linkedin, x=payload.x, mock=False)
