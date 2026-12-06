"""Task 5 contract tests: resume metadata is stored metadata-only, scoped to the
cookie-authenticated user, and any raw-content field is rejected."""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", "test-secret-0123456789abcdef0123456789")
    return TestClient(app)


def sign_in(client: TestClient, email: str = "ada@example.com", name: str = "Ada Lovelace") -> None:
    assert client.post("/api/auth/mock-sign-in", json={"name": name, "email": email}).status_code == 200


def test_resume_metadata_save_is_scoped_and_metadata_only(client):
    sign_in(client)
    payload = {
        "file_name": "cv.pdf",
        "file_type": "application/pdf",
        "size_bytes": 12345,
        "extraction_status": "mock-extracted",
    }
    created = client.post("/api/records/resume-metadata", json=payload)
    assert created.status_code == 201
    body = created.json()
    assert body["file_name"] == "cv.pdf"
    assert body["extraction_status"] == "mock-extracted"
    # No content-like field exists anywhere in the stored record.
    assert not any("content" in key or "text" in key for key in body)

    listed = client.get("/api/records/resume-metadata").json()
    assert len(listed) == 1 and listed[0]["size_bytes"] == 12345


def test_raw_content_field_is_rejected(client):
    sign_in(client)
    payload = {
        "file_name": "cv.pdf",
        "file_type": "application/pdf",
        "size_bytes": 100,
        "content": "RAW RESUME TEXT MUST NEVER REACH THE SERVER",
    }
    response = client.post("/api/records/resume-metadata", json=payload)
    assert response.status_code == 422
    assert client.get("/api/records/resume-metadata").json() == []


def test_resume_metadata_validation(client):
    sign_in(client)
    assert client.post("/api/records/resume-metadata", json={"file_name": "cv.pdf", "file_type": "application/pdf", "size_bytes": 0}).status_code == 422
    assert client.post("/api/records/resume-metadata", json={"file_name": "cv.pdf", "file_type": "application/pdf", "size_bytes": 51 * 1024 * 1024}).status_code == 422
    # The MIME/extension allowlist (PDF/DOCX only) is enforced client-side before any request;
    # the server additionally rejects unknown extraction statuses.
    assert client.post("/api/records/resume-metadata", json={"file_name": "cv.pdf", "file_type": "application/pdf", "size_bytes": 10, "extraction_status": "parsed"}).status_code == 422


def test_resume_metadata_is_user_scoped(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", "test-secret-0123456789abcdef0123456789")
    client_a = TestClient(app)
    client_b = TestClient(app)
    sign_in(client_a, "ada@example.com", "Ada")
    sign_in(client_b, "bob@example.com", "Bob")
    client_a.post("/api/records/resume-metadata", json={"file_name": "ada.pdf", "file_type": "application/pdf", "size_bytes": 5})

    assert client_b.get("/api/records/resume-metadata").json() == []
    other = client_a.get("/api/records/resume-metadata").json()
    assert client_b.delete(f"/api/records/resume-metadata/{other[0]['id']}").status_code == 404
