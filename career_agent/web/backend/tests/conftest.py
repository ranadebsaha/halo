import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client(monkeypatch):
    """Test client with mock mode on and no provider configuration present."""
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    for var in ("MODEL_BASE_URL", "MODEL_NAME", "MODEL_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    return TestClient(app)


@pytest.fixture()
def real_mode_client(monkeypatch):
    """Test client with mock mode explicitly off and no endpoint configured."""
    monkeypatch.setenv("CAREER_AGENT_MOCK", "false")
    for var in ("MODEL_BASE_URL", "MODEL_NAME", "MODEL_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    return TestClient(app, raise_server_exceptions=False)
