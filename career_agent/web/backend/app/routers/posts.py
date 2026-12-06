from fastapi import APIRouter

from .. import config, mock_data
from ..schemas import PostsDraftRequest, PostsDraftResponse
from ..services.inference import require_connected

router = APIRouter(prefix="/posts", tags=["posts"])


@router.post("/draft", response_model=PostsDraftResponse)
def draft(request: PostsDraftRequest) -> PostsDraftResponse:
    require_connected("/api/posts/draft")
    return mock_data.mock_posts(mock=config.mock_mode())
