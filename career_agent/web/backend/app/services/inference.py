"""Provider abstraction. In mock mode no provider is contacted. In real mode only
the chat endpoint is connected; the structured endpoints raise
EndpointNotConnectedError, which the app maps to a clear 501. The
OpenAI-compatible endpoint is read from the environment at request time; missing
configuration raises ProviderConfigError, which the app maps to a clear 502."""

from __future__ import annotations

from typing import Any

import httpx

from .. import config, mock_data
from ..schemas import ChatMessage, Task
from .agent import SYSTEM_PROMPT, TASK_INSTRUCTIONS


class ProviderConfigError(RuntimeError):
    """Raised when real mode is enabled but the endpoint is not configured."""


class EndpointNotConnectedError(RuntimeError):
    """Raised in real mode by endpoints whose real responses are not yet parsed."""


def generate_chat(task: Task, messages: list[ChatMessage], source_context: str) -> str:
    """Return the assistant reply for a chat task. Mock mode never touches a provider."""
    if config.mock_mode():
        return mock_data.mock_chat_reply(task)

    base_url, model, api_key = config.model_endpoint()
    if not base_url or not model:
        raise ProviderConfigError(
            "Mock mode is disabled and the private endpoint is not configured: "
            f"set {config.MODEL_BASE_URL_ENV} and {config.MODEL_NAME_ENV} in the environment."
        )

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    last_user = next(m.content for m in reversed(messages) if m.role == "user")
    chat_messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Task: {task.value}\n{TASK_INSTRUCTIONS[task]}\n\n"
                f"SOURCE CONTEXT:\n{source_context}\n\nREQUEST:\n{last_user}"
            ),
        },
    ]
    payload: dict[str, Any] = {
        "model": model,
        "messages": chat_messages,
        "temperature": 0.2,
        "max_tokens": 1024,
    }
    try:
        response = httpx.post(f"{base_url}/chat/completions", headers=headers, json=payload, timeout=180.0)
        response.raise_for_status()
        body = response.json()
        return str(body["choices"][0]["message"]["content"]).strip()
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
        raise RuntimeError(f"Private model request failed: {error}") from error


def require_connected(endpoint: str) -> None:
    """Refuse a structured endpoint in real mode until its response parsing lands."""
    if not config.mock_mode():
        raise EndpointNotConnectedError(
            f"{endpoint} is not connected to live inference yet: only /api/chat is. "
            "Run with CAREER_AGENT_MOCK=true for deterministic fixtures."
        )
