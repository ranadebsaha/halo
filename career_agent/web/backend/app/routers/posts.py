from fastapi import APIRouter, Depends

from .. import config, mock_data
from ..dependencies import get_current_user
from ..schemas import PostsDraftRequest, PostsDraftResponse
from ..services.inference import generate_posts

router = APIRouter(prefix="/posts", tags=["posts"])


# A session is required even though the route reads no stored record: in live
# mode it spends provider budget (Task 24).
@router.post("/draft", response_model=PostsDraftResponse)
def draft(request: PostsDraftRequest, user: dict = Depends(get_current_user)) -> PostsDraftResponse:
    if config.mock_mode():
        return mock_data.mock_posts(mock=True)
    payload = generate_posts(request.status, request.details, request.source_context)
    return PostsDraftResponse(linkedin=payload.linkedin, x=payload.x, mock=False)
