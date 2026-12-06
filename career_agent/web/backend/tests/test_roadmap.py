"""Task 9 roadmap tests: user-supplied source CRUD/validation, source-linked
roadmap items, server-side ownership enforcement, cross-user isolation, and
reversible completion with honest timestamps."""

import re

import pytest
from fastapi.testclient import TestClient

from app.main import app

ISO_TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")


@pytest.fixture()
def client_a(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "a.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", "test-secret-0123456789abcdef0123456789")
    for var in ("MODEL_BASE_URL", "MODEL_NAME", "MODEL_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    return TestClient(app)


@pytest.fixture()
def client_b(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "b.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", "test-secret-0123456789abcdef0123456789")
    for var in ("MODEL_BASE_URL", "MODEL_NAME", "MODEL_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    return TestClient(app)


def sign_in(client: TestClient, email: str, name: str) -> None:
    response = client.post("/api/auth/mock-sign-in", json={"name": name, "email": email})
    assert response.status_code == 200


def add_source(client: TestClient, **overrides) -> dict:
    payload = {"kind": "course", "title": "Example course", "url": "https://example.invalid/course", "note": ""}
    payload.update(overrides)
    response = client.post("/api/records/sources", json=payload)
    assert response.status_code == 201, response.json()
    return response.json()


# --- source CRUD and validation ---


def test_source_crud_roundtrip(client_a):
    sign_in(client_a, "ada@example.com", "Ada Lovelace")
    created = add_source(client_a, kind="video", title="  Playlist  ", note="note")
    assert created["title"] == "Playlist"  # stripped
    assert created["kind"] == "video"
    assert created["url"] == "https://example.invalid/course"
    listed = client_a.get("/api/records/sources").json()
    assert [s["id"] for s in listed] == [created["id"]]
    assert client_a.delete(f"/api/records/sources/{created['id']}").status_code == 204
    assert client_a.get("/api/records/sources").json() == []
    assert client_a.delete(f"/api/records/sources/{created['id']}").status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"kind": "course", "title": "t", "url": "http://example.com/x"},  # not HTTPS
        {"kind": "course", "title": "t", "url": "ftp://example.com/x"},
        {"kind": "course", "title": "t", "url": "example.com/x"},  # no scheme
        {"kind": "course", "title": "t", "url": "https://"},  # no host
        {"kind": "course", "title": "t", "url": "https://exa mple.com/x"},  # whitespace
        {"kind": "course", "title": "", "url": "https://example.com/x"},
        {"kind": "course", "title": "   ", "url": "https://example.com/x"},  # blank title
        {"kind": "course", "title": "t", "url": ""},
        {"kind": "wat", "title": "t", "url": "https://example.com/x"},  # bad kind
        {"kind": "course", "title": "t", "url": "https://example.com/x", "user_id": 2},  # identity override
    ],
)
def test_source_validation_rejects_bad_input(client_a, payload):
    sign_in(client_a, "ada@example.com", "Ada Lovelace")
    response = client_a.post("/api/records/sources", json=payload)
    assert response.status_code == 422
    assert client_a.get("/api/records/sources").json() == []


def test_source_requires_auth(client_a):
    assert client_a.get("/api/records/sources").status_code == 401
    assert client_a.post(
        "/api/records/sources", json={"kind": "course", "title": "t", "url": "https://example.com/x"}
    ).status_code == 401


# --- roadmap item creation requires an owned source ---


def test_roadmap_item_requires_existing_owned_source(client_a):
    sign_in(client_a, "ada@example.com", "Ada Lovelace")
    # missing source_id
    assert client_a.post("/api/records/roadmap", json={"title": "Do DSA"}).status_code == 422
    # nonexistent source
    assert client_a.post("/api/records/roadmap", json={"title": "Do DSA", "source_id": 99}).status_code == 422
    # blank title
    source = add_source(client_a)
    assert (
        client_a.post("/api/records/roadmap", json={"title": "   ", "source_id": source["id"]}).status_code == 422
    )
    # bare URL is not provenance anymore
    assert (
        client_a.post(
            "/api/records/roadmap", json={"title": "Do DSA", "source_url": "https://example.com/x"}
        ).status_code
        == 422
    )
    created = client_a.post("/api/records/roadmap", json={"title": "Do DSA", "source_id": source["id"]})
    assert created.status_code == 201
    body = created.json()
    assert body["source_id"] == source["id"]
    assert body["done"] == 0 and body["completed_at"] is None
    assert body["source_title"] == "Example course"
    assert body["source_url"] == "https://example.invalid/course"


def test_roadmap_list_carries_source_provenance(client_a):
    sign_in(client_a, "ada@example.com", "Ada Lovelace")
    source = add_source(client_a, kind="video", title="NPTEL-style playlist", url="https://example.invalid/videos")
    client_a.post("/api/records/roadmap", json={"title": "Watch first module", "source_id": source["id"]})
    items = client_a.get("/api/records/roadmap").json()
    assert len(items) == 1
    assert items[0]["source_title"] == "NPTEL-style playlist"
    assert items[0]["source_url"] == "https://example.invalid/videos"
    # "source_url" in the response is the joined source record's URL only.
    assert "source_url" not in items[0] or items[0]["source_url"] == "https://example.invalid/videos"


def test_roadmap_item_provenance_survives_source_deletion_as_null(client_a):
    sign_in(client_a, "ada@example.com", "Ada Lovelace")
    source = add_source(client_a)
    item = client_a.post("/api/records/roadmap", json={"title": "Read docs", "source_id": source["id"]}).json()
    assert client_a.delete(f"/api/records/sources/{source['id']}").status_code == 204
    items = client_a.get("/api/records/roadmap").json()
    assert items[0]["id"] == item["id"]  # item preserved
    assert items[0]["source_id"] is None
    assert items[0]["source_title"] is None and items[0]["source_url"] is None  # nothing invented


# --- cross-user isolation ---


def test_cross_user_isolation_for_sources_and_roadmap(client_a, client_b, tmp_path, monkeypatch):
    # Point both clients at the SAME database so isolation is genuinely exercised.
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "shared.db"))
    sign_in(client_a, "ada@example.com", "Ada Lovelace")
    sign_in(client_b, "bob@example.com", "Bob Stone")

    source_a = add_source(client_a, title="Ada's source")
    item_a = client_a.post("/api/records/roadmap", json={"title": "Ada's action", "source_id": source_a["id"]}).json()

    # B cannot see A's sources or roadmap items.
    assert client_b.get("/api/records/sources").json() == []
    assert client_b.get("/api/records/roadmap").json() == []

    # B cannot reference A's source (ownership enforced server-side).
    bad = client_b.post("/api/records/roadmap", json={"title": "Steal", "source_id": source_a["id"]})
    assert bad.status_code == 422

    # B cannot complete, undo, or delete A's item.
    assert client_b.patch(f"/api/records/roadmap/{item_a['id']}", json={"done": True}).status_code == 404
    assert client_b.delete(f"/api/records/roadmap/{item_a['id']}").status_code == 404
    assert client_b.delete(f"/api/records/sources/{source_a['id']}").status_code == 404

    # A's data is untouched.
    assert len(client_a.get("/api/records/roadmap").json()) == 1
    assert client_a.get("/api/records/roadmap").json()[0]["done"] == 0


# --- reversible completion with honest timestamps ---


def test_complete_and_undo_are_reversible_with_timestamps(client_a):
    sign_in(client_a, "ada@example.com", "Ada Lovelace")
    source = add_source(client_a)
    item = client_a.post("/api/records/roadmap", json={"title": "Finish course", "source_id": source["id"]}).json()

    done = client_a.patch(f"/api/records/roadmap/{item['id']}", json={"done": True})
    assert done.status_code == 200
    assert done.json()["done"] == 1
    assert ISO_TS.match(done.json()["completed_at"])
    completed_at = done.json()["completed_at"]

    # undo clears the completion and the timestamp honestly
    undone = client_a.patch(f"/api/records/roadmap/{item['id']}", json={"done": False})
    assert undone.status_code == 200
    assert undone.json()["done"] == 0
    assert undone.json()["completed_at"] is None

    # completing again writes a fresh timestamp
    again = client_a.patch(f"/api/records/roadmap/{item['id']}", json={"done": True}).json()
    assert again["done"] == 1 and ISO_TS.match(again["completed_at"])
    assert again["completed_at"] >= completed_at

    # completion update validation: done must be a real boolean, no extra fields
    assert client_a.patch(f"/api/records/roadmap/{item['id']}", json={"done": "yes"}).status_code == 422
    assert client_a.patch(f"/api/records/roadmap/{item['id']}", json={"done": True, "user_id": 1}).status_code == 422
    # unknown item
    assert client_a.patch("/api/records/roadmap/999", json={"done": True}).status_code == 404


def test_roadmap_requires_auth(client_a):
    assert client_a.get("/api/records/roadmap").status_code == 401
    assert client_a.post("/api/records/roadmap", json={"title": "x", "source_id": 1}).status_code == 401
