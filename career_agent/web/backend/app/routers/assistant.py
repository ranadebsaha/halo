"""Task 21 contextual assistant API.

Two authenticated routes. `GET /api/assistant/context` returns the exact trusted
context the server would use, so the UI can disclose it instead of implying the
assistant knows more than it does. `POST /api/assistant/chat` accepts only the
conversation, assembles that context server-side, and answers through the same
generate_chat seam as /api/chat — mock mode answers deterministically and never
contacts a provider, and live mode without endpoint configuration is the same
clear 502.

Durable cross-session summaries are not implemented: no transcript is stored.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from .. import config
from ..db.repository import Repository
from ..dependencies import get_current_user, get_repository
from ..assistant_schemas import AssistantChatRequest
from ..schemas import Task
from ..services.assistant import build_trusted_context
from ..services.inference import generate_chat

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.get("/context")
def assistant_context(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return build_trusted_context(repo, user["id"])


@router.post("/chat")
def assistant_chat(
    body: AssistantChatRequest,
    user: dict = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
):
    if not any(message.role == "user" for message in body.messages):
        raise HTTPException(status_code=422, detail="The conversation must contain a user message.")
    context = build_trusted_context(repo, user["id"])
    reply = generate_chat(Task.GUIDANCE, body.messages, context["text"])
    return {
        "reply": reply,
        "context": {
            "sources": context["sources"],
            "chars": context["chars"],
            "truncated": context["truncated"],
            "available": context["available"],
        },
        "mock": config.mock_mode(),
    }
