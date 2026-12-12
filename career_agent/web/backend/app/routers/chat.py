"""Stateless task passthrough.

The route reads no stored record — it answers from the request alone — but it
still requires a session (Task 24): in live mode it spends provider budget, so an
anonymous caller must not be able to trigger it. The user-scoped assistant route
is `/api/assistant/chat`.
"""

from fastapi import APIRouter, Depends

from .. import config, mock_data
from ..dependencies import get_current_user
from ..schemas import ChatRequest, ChatResponse
from ..services.inference import generate_chat

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
def chat(request: ChatRequest, user: dict = Depends(get_current_user)) -> ChatResponse:
    reply = generate_chat(request.task, request.messages, request.source_context)
    return ChatResponse(task=request.task, reply=reply, mock=config.mock_mode())
