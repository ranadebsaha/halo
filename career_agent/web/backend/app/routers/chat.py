from fastapi import APIRouter

from .. import config, mock_data
from ..schemas import ChatRequest, ChatResponse
from ..services.inference import generate_chat

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    reply = generate_chat(request.task, request.messages, request.source_context)
    return ChatResponse(task=request.task, reply=reply, mock=config.mock_mode())
