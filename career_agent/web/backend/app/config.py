"""Runtime configuration. Mock mode is on by default; provider settings are read
from environment variables only at request time and are never sent to the client."""

from __future__ import annotations

import os

MOCK_ENV_VAR = "CAREER_AGENT_MOCK"
MODEL_BASE_URL_ENV = "MODEL_BASE_URL"
MODEL_NAME_ENV = "MODEL_NAME"
MODEL_API_KEY_ENV = "MODEL_API_KEY"
TAVILY_API_KEY_ENV = "TAVILY_API_KEY"

_FALSY = {"0", "false", "no", "off"}


def mock_mode() -> bool:
    """Return True unless CAREER_AGENT_MOCK is explicitly set to a falsy value."""
    return os.environ.get(MOCK_ENV_VAR, "true").strip().lower() not in _FALSY


def model_endpoint() -> tuple[str, str, str | None]:
    """Read the private OpenAI-compatible endpoint settings from the environment."""
    base_url = os.environ.get(MODEL_BASE_URL_ENV, "").strip().rstrip("/")
    model = os.environ.get(MODEL_NAME_ENV, "").strip()
    api_key = os.environ.get(MODEL_API_KEY_ENV) or None
    return base_url, model, api_key


def tavily_api_key() -> str | None:
    """The web-search provider key for job discovery, server-only."""
    return os.environ.get(TAVILY_API_KEY_ENV, "").strip() or None
