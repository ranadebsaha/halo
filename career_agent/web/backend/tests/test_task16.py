"""Task 16 tests: secure resume ingestion, reviewed extraction, and the
career-profile deletion lifecycle.

Covers: authentication, PDF/DOCX success, empty/oversize/mismatch/malformed/
encrypted/unsafe-archive/image-only rejections, temp-file cleanup on every path,
no raw bytes/text persisted, mock never contacts a provider, real mode without
config 502s, valid/malformed/schema-invalid extraction, server-owned provenance,
cross-user isolation, replacement/removal/expiry, name match/mismatch without
identity claims, final submit, edit semantics, and career-profile deletion
(confirmation, rollback, session preserved, onboarding reset, account deletion
intact)."""

import io
import json
import os
import sqlite3
import zipfile
from xml.sax.saxutils import escape

import httpx
import pypdf
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import resume_extraction
from app.services.onboarding import ONBOARDING_STEPS, ONBOARDING_VERSION

SECRET = "test-secret-0123456789abcdef0123456789"

RESUME_LINES = [
    "Ada Lovelace",
    "Location: Bengaluru, India",
    "Final-year B.Tech CSE student.",
    "Skills: Python, SQL, Git",
    "GitHub: https://github.com/adalovelace",
    "ZQX-MARKER-773 should never be returned or stored",
]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    for var in ("MODEL_BASE_URL", "MODEL_NAME", "MODEL_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    resume_extraction._upload_limiter._hits.clear()
    return TestClient(app)


@pytest.fixture()
def live_client(tmp_path, monkeypatch):
    """Mock mode off, endpoint configured but transport stubbed per-test."""
    monkeypatch.setenv("CAREER_AGENT_MOCK", "false")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    monkeypatch.setenv("MODEL_BASE_URL", "http://model.test")
    monkeypatch.setenv("MODEL_NAME", "test-model")
    monkeypatch.delenv("MODEL_API_KEY", raising=False)
    resume_extraction._upload_limiter._hits.clear()
    return TestClient(app, raise_server_exceptions=False)


def sign_in(client: TestClient, email: str, name: str) -> None:
    response = client.post("/api/auth/mock-sign-in", json={"name": name, "email": email})
    assert response.status_code == 200


def _pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(lines: list[str], password: str | None = None) -> bytes:
    """A minimal, well-formed single-page PDF with extractable text."""
    parts = ["BT", "/F1 12 Tf", "72 720 Td", "14 TL"]
    for index, line in enumerate(lines):
        if index:
            parts.append("T*")
        parts.append(f"({_pdf_escape(line)}) Tj")
    parts.append("ET")
    stream = "\n".join(parts).encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref_pos = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
    data = bytes(out)
    if password:
        writer = pypdf.PdfWriter()
        writer.append(pypdf.PdfReader(io.BytesIO(data)))
        writer.encrypt(password)
        buffer = io.BytesIO()
        writer.write(buffer)
        return buffer.getvalue()
    return data


def make_blank_pdf() -> bytes:
    """A valid one-page PDF with no text (image-only/scanned shape)."""
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def make_docx(paragraphs: list[str]) -> bytes:
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    body = "".join(f"<w:p><w:r><w:t>{escape(p)}</w:t></w:r></w:p>" for p in paragraphs)
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("word/document.xml", document)
    return buffer.getvalue()


def upload(client: TestClient, name: str, content: bytes, mime: str = "application/pdf"):
    return client.post("/api/resume/upload", files={"file": (name, content, mime)})


def delete_json(client: TestClient, path: str, body: dict):
    # This httpx version's Client.delete() has no json= kwarg.
    return client.request("DELETE", path, json=body)


def sample_draft() -> dict:
    return {
        "full_name": "Ada Lovelace",
        "location": "Bengaluru",
        "experience_level": "fresher",
        "goal": "Backend engineer",
        "work_mode": "Hybrid",
        "target_roles": ["Backend Engineer"],
        "target_companies": [],
        "preferred_locations": ["Bengaluru"],
        "education": [{"institution": "Example University", "degree": "B.Tech", "branch": "CSE", "start_year": "2022", "end_year": "2026", "grade": None}],
        "experience": [],
        "skills": ["Python"],
        "projects": [],
        "certifications": [],
        "achievements": [],
        "links": [{"label": "GitHub", "url": "https://github.com/adalovelace"}],
    }


# --- authentication ---


def test_upload_and_extraction_require_session(client):
    assert upload(client, "cv.pdf", make_pdf(RESUME_LINES)).status_code == 401
    assert client.get("/api/resume/extraction").status_code == 401
    assert client.request("DELETE", "/api/resume/extraction").status_code == 401
    assert delete_json(client, "/api/profile/career", {"confirmation": "DELETE MY CAREER PROFILE"}).status_code == 401


def test_mock_extraction_parses_sections_without_a_model(client):
    """Mock mode has no model, so the local parser must still fill the
    sections a typical resume states explicitly — education, internship,
    skills and projects — and infer experienced from a recorded role."""
    lines = [
        "Ranadeb Saha",
        "Location: Kolkata, India",
        "EDUCATION",
        "Example University",
        "B.Tech in Computer Science 2020 - 2024 CGPA 8.5",
        "EXPERIENCE",
        "Software Intern at Acme Labs Jun 2023 - Dec 2023",
        "Built REST APIs and wrote tests",
        "SKILLS",
        "Python, React, SQL",
        "PROJECTS",
        "Career Atlas",
        "Built a career workspace app",
        "Tech: React, FastAPI",
    ]
    sign_in(client, "ranadeb@example.com", "Ranadeb Saha")
    response = upload(client, "cv.pdf", make_pdf(lines))
    assert response.status_code == 200, response.text
    fields = response.json()["fields"]
    assert fields["education"][0]["value"]["institution"] == "Example University"
    assert fields["education"][0]["value"]["end_year"] == "2024"
    assert fields["experience"][0]["value"]["kind"] == "internship"
    assert fields["experience"][0]["value"]["organization"] == "Acme Labs"
    assert fields["experience_level"]["value"] == "experienced"
    assert [s["value"] for s in fields["skills"]] == ["Python", "React", "SQL"]
    assert fields["projects"][0]["value"]["title"] == "Career Atlas"
    assert fields["projects"][0]["value"]["technologies"] == "React, FastAPI"


# --- happy paths ---


def test_pdf_upload_success_mock_extraction(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = upload(client, "cv.pdf", make_pdf(RESUME_LINES))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "ready"
    assert body["mock"] is True
    assert body["name_mismatch"] is False  # match is NOT a verification claim
    assert body["resume"]["file_name"] == "cv.pdf"
    assert body["resume"]["extraction_status"] == "extracted"
    fields = body["fields"]
    assert fields["full_name"]["value"] == "Ada Lovelace"
    assert fields["full_name"]["provenance"]["source"] == "resume"
    assert fields["full_name"]["provenance"]["run"] == body["run_id"]
    assert fields["location"]["value"] == "Bengaluru, India"
    assert fields["experience_level"]["value"] == "fresher"
    assert [s["value"] for s in fields["skills"]] == ["Python", "SQL", "Git"]
    assert fields["education"] == []  # not present -> stays empty, never inferred
    # Raw text never leaves the server in the response.
    assert "ZQX-MARKER-773" not in json.dumps(body)
    # GET returns the same server-owned draft.
    stored = client.get("/api/resume/extraction").json()
    assert stored["run_id"] == body["run_id"]
    assert stored["fields"]["full_name"]["provenance"]["run"] == body["run_id"]


def test_docx_upload_success(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = upload(
        client,
        "resume.docx",
        make_docx(RESUME_LINES),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "ready"
    assert body["fields"]["full_name"]["value"] == "Ada Lovelace"
    assert body["parser_version"] == "docx-stdlib-zip-1"


# --- rejection paths ---


def test_empty_file_rejected(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = upload(client, "cv.pdf", b"")
    assert response.status_code == 422
    assert response.json()["code"] == "empty"


def test_over_10mb_rejected_while_streaming(client, monkeypatch):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    big = b"%PDF-1.4\n" + b"A" * (resume_extraction.MAX_FILE_BYTES + 1)
    response = upload(client, "big.pdf", big)
    assert response.status_code == 413
    assert response.json()["code"] == "too_large"

    # Content-Length is never trusted: a stub stream whose declared size lies
    # is still cut off at the cap mid-read.
    class _StubFile:
        filename = "liar.pdf"
        content_type = "application/pdf"

        def __init__(self):
            self._sent = 0

        async def read(self, size=-1):
            self._sent += 1
            return b"A" * 65536

        async def close(self):
            return None

    with pytest.raises(resume_extraction.ResumeRejected) as excinfo:
        import asyncio

        asyncio.run(resume_extraction._stream_to_temp_file(_StubFile(), ".pdf"))
    assert excinfo.value.status_code == 413


def test_extension_mime_signature_mismatch(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    # Unsupported extension.
    assert upload(client, "cv.txt", b"hello", "text/plain").status_code == 415
    # Declared MIME does not match the extension.
    response = upload(client, "cv.pdf", make_pdf(RESUME_LINES), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert response.status_code == 415
    assert response.json()["code"] == "type_mismatch"
    # Unknown declared MIME.
    assert upload(client, "cv.pdf", make_pdf(RESUME_LINES), "application/octet-stream").status_code == 415
    # PDF signature claimed as DOCX.
    response = upload(client, "cv.docx", make_pdf(RESUME_LINES), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert response.status_code == 422
    assert response.json()["code"] == "bad_signature"
    # Random bytes as PDF.
    response = upload(client, "cv.pdf", b"this is not a pdf at all, just text bytes")
    assert response.status_code == 422
    assert response.json()["code"] == "bad_signature"


def test_malformed_and_truncated_documents(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    full = make_pdf(RESUME_LINES)
    response = upload(client, "cv.pdf", full[: len(full) - 800])  # cut the %%EOF trailer
    assert response.status_code == 422
    assert response.json()["code"] in {"truncated", "malformed"}
    # Valid ZIP container but not a DOCX.
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("random.txt", "hello")
    response = upload(client, "cv.docx", buffer.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert response.status_code == 422
    assert response.json()["code"] == "malformed"


def test_encrypted_pdf_rejected(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = upload(client, "cv.pdf", make_pdf(RESUME_LINES, password="s3cret"))
    assert response.status_code == 422
    assert response.json()["code"] == "encrypted"
    assert "password" in response.json()["detail"].lower()


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

_DOCX_BODY = (
    b"<w:document xmlns:w='http://schemas.openxmlformats.org/wordprocessingml/2006/main'>"
    b"<w:body><w:p><w:r><w:t>" + b"Ada Lovelace " * 10 + b"</w:t></w:r></w:p></w:body></w:document>"
)


def _docx_with_entries(entries: list[tuple[str, bytes]]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries:
            archive.writestr(name, data)
    return buffer.getvalue()


def _docx_base() -> list[tuple[str, bytes]]:
    return [("[Content_Types].xml", b"<Types/>"), ("word/document.xml", _DOCX_BODY)]


def _set_encrypted_flag(data: bytes) -> bytes:
    """Set bit 0 (encrypted) of the general-purpose flag in every local and
    central header, simulating an encrypted archive entry."""
    out = bytearray(data)
    for signature, flag_offset in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        start = 0
        while True:
            pos = out.find(signature, start)
            if pos == -1:
                break
            out[pos + flag_offset] |= 0x1
            start = pos + 4
    return bytes(out)


def test_docx_path_traversal_entry_rejected(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    # zipfile sanitizes entry names on write, so rename at the byte level with
    # an equal-length name to simulate a hostile archive (never extracted to disk).
    data = _docx_with_entries(_docx_base() + [("aaaaaaaaaaa", b"x")])
    data = data.replace(b"aaaaaaaaaaa", b"a/../evil.x")
    response = upload(client, "cv.docx", data, DOCX_MIME)
    assert response.status_code == 422 and response.json()["code"] == "unsafe_archive"


def test_docx_encrypted_entry_rejected(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = upload(client, "cv.docx", _set_encrypted_flag(_docx_with_entries(_docx_base())), DOCX_MIME)
    assert response.status_code == 422 and response.json()["code"] == "encrypted"


def test_docx_too_many_entries_rejected(client, monkeypatch):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    monkeypatch.setattr(resume_extraction, "MAX_ZIP_ENTRIES", 4)
    entries = _docx_base() + [(f"x{i}.xml", b"x") for i in range(5)]
    response = upload(client, "cv.docx", _docx_with_entries(entries), DOCX_MIME)
    assert response.status_code == 422 and response.json()["code"] == "unsafe_archive"


def test_docx_excessive_decompression_rejected(client, monkeypatch):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    monkeypatch.setattr(resume_extraction, "MAX_ZIP_UNCOMPRESSED", 1024)
    entries = [("[Content_Types].xml", b"<Types/>"), ("word/document.xml", b"A" * 4096)]
    response = upload(client, "cv.docx", _docx_with_entries(entries), DOCX_MIME)
    assert response.status_code == 422 and response.json()["code"] == "unsafe_archive"


def test_image_only_pdf_honest_ocr_refusal(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = upload(client, "scan.pdf", make_blank_pdf())
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "no_text"
    assert "OCR" in body["detail"] and "not supported yet" in body["detail"]


def test_meaningful_text_required(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = upload(client, "tiny.pdf", make_pdf(["Hi"]))
    assert response.status_code == 422
    assert response.json()["code"] == "no_text"


# --- temp cleanup + no persistence of raw bytes/text ---


def test_temp_files_cleaned_on_success_and_failure(client, tmp_path, monkeypatch):
    temp_dir = tmp_path / "temptest"
    temp_dir.mkdir()
    monkeypatch.setenv("TMP", str(temp_dir))
    monkeypatch.setenv("TEMP", str(temp_dir))
    sign_in(client, "ada@example.com", "Ada Lovelace")
    assert upload(client, "cv.pdf", make_pdf(RESUME_LINES)).status_code == 200
    assert os.listdir(temp_dir) == []
    assert upload(client, "bad.pdf", b"junk bytes").status_code == 422
    assert os.listdir(temp_dir) == []
    assert upload(client, "big.pdf", b"%PDF-1.4\n" + b"A" * (resume_extraction.MAX_FILE_BYTES + 1)).status_code == 413
    assert os.listdir(temp_dir) == []


def test_raw_bytes_and_text_never_persisted(client, tmp_path):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = upload(client, "cv.pdf", make_pdf(RESUME_LINES))
    assert response.status_code == 200
    db = sqlite3.connect(tmp_path / "test.db")
    row = db.execute("SELECT draft_json FROM extraction_drafts").fetchone()
    assert row is not None
    assert "ZQX-MARKER-773" not in row[0]
    assert "should never be returned" not in row[0]
    meta = db.execute("SELECT file_name, file_type, size_bytes, extraction_status FROM resume_metadata").fetchall()
    assert meta and meta[0][3] == "extracted"
    # No table stores raw content: scan every text column of user tables.
    for table in ("extraction_drafts", "resume_metadata", "profile_drafts"):
        cols = [r[1] for r in db.execute(f"PRAGMA table_info({table})")]
        for col in cols:
            values = db.execute(f"SELECT {col} FROM {table}").fetchall()
            assert all("ZQX-MARKER-773" not in str(v) for v in values), (table, col)
    db.close()


# --- mock mode never contacts a provider ---


def test_mock_mode_never_contacts_provider(client, monkeypatch):
    def _fail(*args, **kwargs):
        raise AssertionError("mock mode must never contact a provider")

    monkeypatch.setattr(httpx, "post", _fail)
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = upload(client, "cv.pdf", make_pdf(RESUME_LINES))
    assert response.status_code == 200
    assert response.json()["mock"] is True


# --- real mode boundaries ---


def test_real_mode_missing_config_is_502(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "false")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    for var in ("MODEL_BASE_URL", "MODEL_NAME", "MODEL_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    resume_extraction._upload_limiter._hits.clear()
    client = TestClient(app, raise_server_exceptions=False)
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = upload(client, "cv.pdf", make_pdf(RESUME_LINES))
    assert response.status_code == 502
    assert "not configured" in response.json()["detail"]


class _FakeResponse:
    def __init__(self, content: str):
        self._content = content

    def raise_for_status(self):
        return None

    def json(self):
        return {"choices": [{"message": {"content": self._content}}]}


def _install_model(monkeypatch, content: str) -> dict:
    captured: dict = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured.update(url=url, headers=headers or {}, json=json or {})
        return _FakeResponse(content)

    monkeypatch.setattr(httpx, "post", fake_post)
    return captured


VALID_EXTRACTION = json.dumps({
    "full_name": "Ada Lovelace",
    "location": "Bengaluru",
    "experience_level": "fresher",
    "links": [{"label": "GitHub", "url": "https://github.com/adalovelace"}],
    "education": [{"institution": "Example University", "degree": "B.Tech", "start_year": "2022", "end_year": "2026", "note": "years approximate"}],
    "experience": [{"kind": "internship", "organization": "Acme", "role": "SWE Intern", "is_current": False}],
    "skills": ["Python", "python", "SQL"],
    "projects": [{"title": "Portfolio", "technologies": "React", "url": "https://example.com/portfolio"}],
    "certifications": [{"title": "AWS CP", "issuer": "Amazon", "url": "https://aws.amazon.com/cert"}],
    "achievements": [],
})


def test_real_mode_valid_extraction_and_minimum_payload(live_client, monkeypatch):
    sign_in(live_client, "ada@example.com", "Ada Lovelace")
    captured = _install_model(monkeypatch, VALID_EXTRACTION)
    response = upload(live_client, "cv.pdf", make_pdf(RESUME_LINES))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mock"] is False
    fields = body["fields"]
    assert fields["full_name"]["value"] == "Ada Lovelace"
    # Normalized duplicate skills deduped without merging records.
    assert [s["value"] for s in fields["skills"]] == ["Python", "SQL"]
    # Warning metadata preserved.
    assert fields["education"][0]["warning"] == "years approximate"
    # Server-owned provenance on every entry.
    for section in fields.values():
        entries = section if isinstance(section, list) else [section]
        for entry in entries:
            assert entry["provenance"] == {"source": "resume", "run": body["run_id"]}
    # Minimum necessary payload: only the resume text + schema, no account data.
    sent = json.dumps(captured["json"])
    assert "ada@example.com" not in sent
    assert "Ada Lovelace" in sent  # resume text only
    assert "Bearer" not in json.dumps(captured["headers"])  # no key configured


@pytest.mark.parametrize(
    "content",
    [
        "not json at all",
        json.dumps({"full_name": 123}),
        json.dumps({"links": [{"label": "x", "url": "http://insecure.example.com"}]}),
        json.dumps({"education": [{"degree": "B.Tech"}]}),  # missing institution
        json.dumps({"skills": "Python"}),  # wrong type
    ],
)
def test_real_mode_malformed_or_schema_invalid_extraction_502(live_client, monkeypatch, content):
    sign_in(live_client, "ada@example.com", "Ada Lovelace")
    _install_model(monkeypatch, content)
    response = upload(live_client, "cv.pdf", make_pdf(RESUME_LINES))
    assert response.status_code == 502
    # A failed extraction must not destroy an existing reviewed profile or draft.
    assert live_client.get("/api/resume/extraction").status_code == 404


# --- provenance forgery + isolation + lifecycle ---


def test_client_cannot_forge_extraction_provenance(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    upload(client, "cv.pdf", make_pdf(RESUME_LINES))
    # There is no JSON write path for the extraction draft at all.
    forged = {"fields": {"full_name": {"value": "Mallory", "provenance": {"source": "resume", "run": "forged"}}}}
    assert client.post("/api/resume/extraction", json=forged).status_code == 405
    stored = client.get("/api/resume/extraction").json()
    assert stored["fields"]["full_name"]["provenance"]["run"] != "forged"
    assert stored["fields"]["full_name"]["value"] == "Ada Lovelace"
    # Profile draft/submit still reject client provenance (422 via extra=forbid).
    body = {**sample_draft(), "provenance": "resume-extracted"}
    assert client.post("/api/profile/submit", json=body).status_code == 422


def test_cross_user_extraction_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "shared.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    resume_extraction._upload_limiter._hits.clear()
    client_a = TestClient(app)
    client_b = TestClient(app)
    sign_in(client_a, "ada@example.com", "Ada Lovelace")
    sign_in(client_b, "bob@example.com", "Bob Stone")
    assert upload(client_a, "cv.pdf", make_pdf(RESUME_LINES)).status_code == 200
    assert client_b.get("/api/resume/extraction").status_code == 404
    assert client_b.delete("/api/resume/extraction").json()["removed"]["extraction_drafts"] == 0
    assert client_a.get("/api/resume/extraction").status_code == 200


def test_replacement_removal_and_expiry(client, monkeypatch):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    first = upload(client, "cv.pdf", make_pdf(RESUME_LINES)).json()
    second = upload(
        client,
        "new.docx",
        make_docx(RESUME_LINES),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ).json()
    # Newer successful extraction supersedes the earlier draft; metadata replaced.
    stored = client.get("/api/resume/extraction").json()
    assert stored["run_id"] == second["run_id"] != first["run_id"]
    assert stored["resume"]["file_name"] == "new.docx"
    assert len(client.get("/api/records/resume-metadata").json()) == 1
    # Removing the resume removes the unreviewed draft and metadata.
    removed = client.delete("/api/resume/extraction").json()["removed"]
    assert removed["extraction_drafts"] == 1 and removed["resume_metadata"] == 1
    assert client.get("/api/resume/extraction").status_code == 404
    assert client.get("/api/records/resume-metadata").json() == []
    # Expired drafts are unusable and removed.
    monkeypatch.setattr(resume_extraction, "EXTRACTION_TTL_SECONDS", 0)
    upload(client, "cv.pdf", make_pdf(RESUME_LINES))
    assert client.get("/api/resume/extraction").status_code == 404
    db_path = os.environ["CAREER_AGENT_DB_PATH"]
    db = sqlite3.connect(db_path)
    assert db.execute("SELECT COUNT(*) FROM extraction_drafts").fetchone()[0] == 0
    db.close()


def test_name_match_and_mismatch_without_identity_claims(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    match = upload(client, "cv.pdf", make_pdf(RESUME_LINES)).json()
    assert match["name_mismatch"] is False
    assert "verified" not in json.dumps(match).lower()
    resume_extraction._upload_limiter._hits.clear()
    mismatch = upload(client, "other.pdf", make_pdf(["Grace Hopper"] + RESUME_LINES[1:])).json()
    assert mismatch["name_mismatch"] is True
    assert "verified" not in json.dumps(mismatch).lower()


# --- final submit, edit semantics ---


def test_final_submit_persists_links_and_completes_onboarding(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    upload(client, "cv.pdf", make_pdf(RESUME_LINES))
    response = client.post("/api/profile/submit", json=sample_draft())
    assert response.status_code == 200
    profile = response.json()
    assert profile["links"][0]["url"] == "https://github.com/adalovelace"
    assert profile["links"][0]["provenance"] == "manual"  # reviewed facts are user-reviewed
    assert profile["resume"]["extraction_status"] == "extracted"
    state = client.get("/api/onboarding/state").json()
    assert state["status"] == "completed" and state["version"] == ONBOARDING_VERSION
    # Non-HTTPS link rejected.
    bad = {**sample_draft(), "links": [{"label": "x", "url": "http://example.com"}]}
    assert client.post("/api/profile/submit", json=bad).status_code == 422


def test_edit_profile_cancel_failure_success(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    client.post("/api/profile/submit", json=sample_draft())
    reviewed_v1 = client.get("/api/profile").json()
    # Incomplete edit draft does not touch reviewed data.
    edited = {**sample_draft(), "skills": ["Rust"], "full_name": "Ada L."}
    client.put("/api/profile/draft", json=edited)
    assert client.get("/api/profile").json()["skills"][0]["value"] == "Python"
    # Failed save leaves reviewed data unchanged.
    bad = {**sample_draft(), "skills": ["  "]}
    assert client.post("/api/profile/submit", json=bad).status_code == 422
    assert client.get("/api/profile").json()["full_name"] == reviewed_v1["full_name"]
    # Successful confirmation atomically replaces the reviewed profile.
    response = client.post("/api/profile/submit", json=edited)
    assert response.status_code == 200
    reviewed_v2 = client.get("/api/profile").json()
    assert [s["value"] for s in reviewed_v2["skills"]] == ["Rust"]
    assert reviewed_v2["full_name"] == "Ada L."


# --- career-profile deletion ---


CAREER_TABLES = (
    "resume_metadata", "extraction_drafts", "profile_drafts", "reviewed_profile",
    "education_entries", "experience_entries", "skills", "projects", "certifications",
    "achievements", "preferred_locations", "profile_links", "targets", "profiles",
    "onboarding_answers", "diagnostic_attempts", "roadmap_items", "sources",
    "opportunities", "events", "applications", "mail_triage", "social_drafts",
)


def _seed_career_data(client: TestClient) -> None:
    sign_in(client, "ada@example.com", "Ada Lovelace")
    upload(client, "cv.pdf", make_pdf(RESUME_LINES))
    client.post("/api/profile/submit", json=sample_draft())
    client.post("/api/records/diagnostic-attempts", json={"role": "SWE", "answers": {"q1": "answer"}})
    client.post("/api/records/applications", json={"title": "SWE", "organization": "Acme", "status": "applied"})


def test_career_profile_deletion_requires_exact_confirmation(client):
    _seed_career_data(client)
    assert delete_json(client, "/api/profile/career", {"confirmation": "delete my career profile"}).status_code == 422
    assert delete_json(client, "/api/profile/career", {"confirmation": "DELETE MY CAREER PROFILE", "user_id": 2}).status_code == 422
    assert delete_json(client, "/api/profile/career", {}).status_code == 422
    # Nothing deleted by the rejected attempts.
    assert client.get("/api/resume/extraction").status_code == 200


def test_career_profile_deletion_transaction_and_onboarding_reset(client, tmp_path):
    _seed_career_data(client)
    response = delete_json(client, "/api/profile/career", {"confirmation": "DELETE MY CAREER PROFILE"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["deleted"]["extraction_drafts"] == 1
    assert body["deleted"]["resume_metadata"] == 1
    assert body["onboarding"]["status"] == "in_progress"
    assert body["onboarding"]["step"] == ONBOARDING_STEPS[0]
    assert body["onboarding"]["version"] == ONBOARDING_VERSION
    # All career tables are empty for the user.
    db = sqlite3.connect(tmp_path / "test.db")
    for table in CAREER_TABLES:
        assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0, table
    # Account + session preserved: still signed in, user row intact.
    assert client.get("/api/auth/me").status_code == 200
    assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
    assert db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] >= 1
    assert db.execute("SELECT COUNT(*) FROM oauth_identities").fetchone()[0] == 0  # none linked; preserved either way
    db.close()
    # Profile reads as fresh; onboarding routes back into setup.
    profile = client.get("/api/profile").json()
    assert profile["full_name"] is None and profile["skills"] == [] and profile["resume"] is None
    state = client.get("/api/onboarding/state").json()
    assert state["step"] == ONBOARDING_STEPS[0] and state["status"] == "in_progress"


def test_career_profile_deletion_rolls_back_on_failure(client, monkeypatch, tmp_path):
    _seed_career_data(client)
    from app.db import repository as repository_module

    monkeypatch.setattr(repository_module, "_CAREER_PROFILE_TABLES", repository_module._CAREER_PROFILE_TABLES + ("no_such_table",))
    response = delete_json(client, "/api/profile/career", {"confirmation": "DELETE MY CAREER PROFILE"})
    assert response.status_code == 500
    assert "rolled back" in response.json()["detail"]
    # Nothing was deleted: extraction draft, reviewed profile, onboarding intact.
    assert client.get("/api/resume/extraction").status_code == 200
    assert client.get("/api/profile").json()["full_name"] == "Ada Lovelace"
    assert client.get("/api/onboarding/state").json()["status"] == "completed"
    db = sqlite3.connect(tmp_path / "test.db")
    assert db.execute("SELECT COUNT(*) FROM extraction_drafts").fetchone()[0] == 1
    db.close()


def test_full_account_deletion_still_works_and_removes_extraction(client, tmp_path):
    _seed_career_data(client)
    response = client.delete("/api/records/me")
    assert response.status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    db = sqlite3.connect(tmp_path / "test.db")
    for table in CAREER_TABLES + ("users", "sessions"):
        assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0, table
    db.close()


def test_original_filename_never_used_as_path_and_metadata_sanitized(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = upload(client, "..\\..\\evil name.pdf", make_pdf(RESUME_LINES))
    assert response.status_code == 200
    body = response.json()
    # Stored metadata is the sanitized basename only.
    assert body["resume"]["file_name"] == "evil name.pdf"
    assert ".." not in body["resume"]["file_name"] and "/" not in body["resume"]["file_name"] and "\\" not in body["resume"]["file_name"]


def test_failed_extraction_does_not_destroy_reviewed_profile(live_client, monkeypatch):
    sign_in(live_client, "ada@example.com", "Ada Lovelace")
    assert live_client.post("/api/profile/submit", json=sample_draft()).status_code == 200
    _install_model(monkeypatch, "not json at all")
    response = upload(live_client, "cv.pdf", make_pdf(RESUME_LINES))
    assert response.status_code == 502
    # The reviewed profile and onboarding completion are untouched.
    profile = live_client.get("/api/profile").json()
    assert profile["full_name"] == "Ada Lovelace"
    assert live_client.get("/api/onboarding/state").json()["status"] == "completed"
    assert live_client.get("/api/resume/extraction").status_code == 404


def test_upload_rate_limited_per_user(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    for _ in range(resume_extraction.UPLOAD_LIMIT_CALLS):
        assert upload(client, "cv.pdf", b"").status_code == 422  # counted, then rejected as empty
    response = upload(client, "cv.pdf", make_pdf(RESUME_LINES))
    assert response.status_code == 429
    assert response.json()["code"] == "rate_limited"
