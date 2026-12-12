import pytest
from fastapi.testclient import TestClient

from app.main import app

# Every model-calling route requires a session (Task 24), so the fixtures that
# exercise them sign in through the gated mock seam. The `client` fixture stays
# deliberately anonymous for the tests that assert 401s.
SESSION_SECRET = "test-secret-0123456789abcdef0123456789"


def sign_in(client: TestClient, email: str = "reviewer@example.com", name: str = "Review User") -> None:
    response = client.post("/api/auth/mock-sign-in", json={"name": name, "email": email})
    assert response.status_code == 200, response.text


def configure_session(tmp_path, monkeypatch, mock: bool) -> None:
    """Give a test the environment a real session needs, without a provider."""
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true" if mock else "false")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "sessions.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SESSION_SECRET)
    for var in ("MODEL_BASE_URL", "MODEL_NAME", "MODEL_API_KEY"):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture()
def client(monkeypatch):
    """Test client with mock mode on, no provider configuration, no session."""
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    for var in ("MODEL_BASE_URL", "MODEL_NAME", "MODEL_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    return TestClient(app)


@pytest.fixture()
def signed_in_client(tmp_path, monkeypatch):
    """Mock mode on, no provider configuration, signed in."""
    configure_session(tmp_path, monkeypatch, mock=True)
    client = TestClient(app)
    sign_in(client)
    return client


@pytest.fixture()
def real_mode_client(tmp_path, monkeypatch):
    """Mock mode explicitly off with no endpoint configured, signed in."""
    configure_session(tmp_path, monkeypatch, mock=False)
    client = TestClient(app, raise_server_exceptions=False)
    sign_in(client)
    return client
