"""Task 16 secure resume ingestion: streaming validation, local text extraction,
and the server-owned extraction draft.

Processing policy (participant-approved): PDF/DOCX only, at most 10 MB enforced
while streaming (Content-Length is never trusted), bytes go to a generated
temporary file that is deleted in a finally path, local text extraction runs
before any model step, and only the structured extraction draft is persisted —
raw file bytes and raw extracted text are never stored. Repeated parsing work is
bounded by a process-local per-user rate limit (the app is local and
single-process; no distributed infrastructure is introduced).

PDF parsing uses the declared `pypdf` dependency (no home-grown PDF parser).
DOCX is an OOXML ZIP container, read with the stdlib `zipfile`/`xml` modules
under strict archive-safety limits (entry count, declared uncompressed size,
per-entry read cap, no traversal/absolute/encrypted entries, no DTD/entities).
"""

from __future__ import annotations

import os
import re
import secrets
import tempfile
import time
import zipfile
from collections import deque
from xml.etree import ElementTree

import pypdf
import pypdf.errors
from fastapi import UploadFile

from .. import config, mock_data
from ..db.repository import Repository
from ..resume_schemas import SCHEMA_VERSION, ResumeExtractionPayload
from .inference import generate_resume_extraction

MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB, enforced while streaming
CHUNK_BYTES = 64 * 1024
MAX_PAGES = 50  # PDF page-extract bound
MAX_TEXT_CHARS = 120_000  # extracted-text bound sent anywhere further
MAX_DOCXML_BYTES = 8 * 1024 * 1024  # word/document.xml read bound
MAX_ZIP_ENTRIES = 512
MAX_ZIP_UNCOMPRESSED = 64 * 1024 * 1024  # decompression-bomb bound
MIN_MEANINGFUL_CHARS = 40  # alphanumeric characters required for "meaningful text"
EXTRACTION_TTL_SECONDS = 24 * 3600  # unreviewed extraction drafts expire after 24 h
UPLOAD_LIMIT_CALLS = 5
UPLOAD_LIMIT_WINDOW_SECONDS = 60

ACCEPTED_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class ResumeRejected(Exception):
    """A safe, parser-trace-free rejection of an upload. `code` is a stable
    machine-readable reason; `detail` is safe to show the user."""

    def __init__(self, status_code: int, code: str, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.code = code
        self.detail = detail


class _LocalRateLimiter:
    """Process-local per-user sliding window. The app is a single local process,
    so an in-memory window is the established local architecture — nothing
    distributed is introduced."""

    def __init__(self, max_calls: int, window_seconds: float) -> None:
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self._hits: dict[int, deque[float]] = {}

    def check(self, key: int) -> None:
        now = time.monotonic()
        window = self._hits.setdefault(key, deque())
        while window and now - window[0] > self.window_seconds:
            window.popleft()
        if len(window) >= self.max_calls:
            raise ResumeRejected(429, "rate_limited", "Too many resume uploads in a short time. Please wait a moment and retry.")
        window.append(now)


_upload_limiter = _LocalRateLimiter(UPLOAD_LIMIT_CALLS, UPLOAD_LIMIT_WINDOW_SECONDS)


def sanitize_filename(filename: str | None, ext: str) -> str:
    """Metadata-only filename: basename, control characters and path separators
    stripped, length-capped. The original filename is never used as a path."""
    base = os.path.basename(filename or "")
    cleaned = re.sub(r"[\x00-\x1f/\\]", "", base).strip().strip(".")
    if not cleaned:
        cleaned = f"resume{ext}"
    return cleaned[:200]


def _declared_mime_ok(content_type: str | None, ext: str) -> bool:
    if not content_type or not content_type.strip():
        return True  # absent declaration falls through to the signature check
    return content_type.strip().lower() == ACCEPTED_TYPES[ext]


def _normalize_extracted_text(text: str) -> str:
    """Normalize control characters without altering factual content: line
    boundaries are preserved, other control bytes become spaces."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()[:MAX_TEXT_CHARS]


def _require_meaningful_text(text: str) -> str:
    normalized = _normalize_extracted_text(text)
    if len(re.sub(r"\W", "", normalized, flags=re.UNICODE)) < MIN_MEANINGFUL_CHARS:
        raise ResumeRejected(
            422,
            "no_text",
            "The document has no meaningful extractable text. Scanned or image-only PDFs need OCR, which is not supported yet.",
        )
    return normalized


def _extract_pdf(path: str) -> tuple[str, str]:
    try:
        with open(path, "rb") as handle:
            head = handle.read(5)
            if head != b"%PDF-":
                raise ResumeRejected(422, "bad_signature", "The file does not have a PDF signature.")
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            handle.seek(max(0, size - 2048))
            tail = handle.read()
        if b"%%EOF" not in tail:
            raise ResumeRejected(422, "truncated", "The PDF looks truncated or malformed.")
        reader = pypdf.PdfReader(path)
        if reader.is_encrypted:
            if reader.decrypt("") == 0:
                raise ResumeRejected(422, "encrypted", "Password-protected or encrypted PDFs are not supported.")
        if len(reader.pages) == 0:
            raise ResumeRejected(422, "malformed", "The PDF has no pages.")
        pages: list[str] = []
        for page in reader.pages[:MAX_PAGES]:
            pages.append(page.extract_text() or "")
    except ResumeRejected:
        raise
    except Exception as error:  # pypdf raises PdfReadError subclasses; never leak a trace
        raise ResumeRejected(422, "malformed", "The PDF could not be read; it may be malformed or corrupted.") from error
    version = f"pypdf-{pypdf.__version__}"
    return _require_meaningful_text("\n\n".join(pages)), version


def _paragraph_text(paragraph: ElementTree.Element) -> str:
    parts: list[str] = []
    for node in paragraph.iter():
        if node.tag == f"{_W_NS}t" and node.text:
            parts.append(node.text)
        elif node.tag == f"{_W_NS}tab":
            parts.append("\t")
        elif node.tag in {f"{_W_NS}br", f"{_W_NS}cr"}:
            parts.append("\n")
    return "".join(parts)


def _extract_docx(path: str) -> tuple[str, str]:
    try:
        if not zipfile.is_zipfile(path):
            raise ResumeRejected(422, "bad_signature", "The file is not a valid DOCX (ZIP) container.")
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                raise ResumeRejected(422, "unsafe_archive", "The DOCX archive has too many entries.")
            names = {info.filename for info in infos}
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise ResumeRejected(422, "malformed", "The DOCX is missing required container parts.")
            declared_total = 0
            for info in infos:
                parts = info.filename.replace("\\", "/").split("/")
                if info.filename.startswith("/") or ".." in parts:
                    raise ResumeRejected(422, "unsafe_archive", "The DOCX archive contains an unsafe entry path.")
                if info.flag_bits & 0x1:
                    raise ResumeRejected(422, "encrypted", "Encrypted or password-protected DOCX files are not supported.")
                declared_total += info.file_size
                if declared_total > MAX_ZIP_UNCOMPRESSED:
                    raise ResumeRejected(422, "unsafe_archive", "The DOCX archive expands beyond the allowed size.")
            with archive.open("word/document.xml") as handle:
                raw = handle.read(MAX_DOCXML_BYTES + 1)
            if len(raw) > MAX_DOCXML_BYTES:
                raise ResumeRejected(422, "unsafe_archive", "The DOCX document part expands beyond the allowed size.")
    except ResumeRejected:
        raise
    except (zipfile.BadZipFile, OSError, RuntimeError) as error:
        raise ResumeRejected(422, "malformed", "The DOCX could not be read; it may be malformed, corrupted, or encrypted.") from error
    if b"<!DOCTYPE" in raw[:4096] or b"<!ENTITY" in raw[:4096]:
        raise ResumeRejected(422, "unsafe_archive", "The DOCX document part contains unsupported markup.")
    try:
        root = ElementTree.fromstring(raw)
    except ElementTree.ParseError as error:
        raise ResumeRejected(422, "malformed", "The DOCX document part is not well-formed XML.") from error
    lines = [_paragraph_text(p) for p in root.iter(f"{_W_NS}p")]
    return _require_meaningful_text("\n".join(lines)), "docx-stdlib-zip-1"


async def _stream_to_temp_file(file: UploadFile, ext: str) -> tuple[str, int]:
    """Stream the upload into a generated temporary file, enforcing the size
    cap while reading. The caller deletes the file in a finally path."""
    fd, tmp_path = tempfile.mkstemp(prefix="rds-resume-", suffix=ext)
    total = 0
    try:
        with os.fdopen(fd, "wb") as out:
            while True:
                chunk = await file.read(CHUNK_BYTES)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_FILE_BYTES:
                    raise ResumeRejected(413, "too_large", "The file is larger than the 10 MB limit.")
                out.write(chunk)
    except BaseException:
        os.unlink(tmp_path)
        raise
    if total == 0:
        os.unlink(tmp_path)
        raise ResumeRejected(422, "empty", "The selected file is empty.")
    return tmp_path, total


def _extract_text(path: str, ext: str) -> tuple[str, str]:
    if ext == ".pdf":
        return _extract_pdf(path)
    return _extract_docx(path)


def build_extraction_draft(payload: ResumeExtractionPayload, run_id: str) -> dict:
    """Map a validated payload into the stored draft shape. Provenance is
    server-owned: every field/entry is stamped with the server-generated run id,
    never with anything a client could supply."""
    provenance = {"source": "resume", "run": run_id}

    def wrap(value, warning: str | None = None) -> dict:
        return {"value": value, "provenance": dict(provenance), "warning": warning}

    return {
        "schema_version": SCHEMA_VERSION,
        "fields": {
            "full_name": wrap(payload.full_name),
            "location": wrap(payload.location),
            "experience_level": wrap(payload.experience_level),
            "links": [wrap(link.model_dump(exclude={"note"}), link.note) for link in payload.links],
            "education": [wrap(e.model_dump(exclude={"note"}), e.note) for e in payload.education],
            "experience": [wrap(e.model_dump(exclude={"note"}), e.note) for e in payload.experience],
            "skills": [wrap(skill) for skill in payload.skills],
            "projects": [wrap(p.model_dump(exclude={"note"}), p.note) for p in payload.projects],
            "certifications": [wrap(c.model_dump(exclude={"note"}), c.note) for c in payload.certifications],
            "achievements": [wrap(a.model_dump(exclude={"note"}), a.note) for a in payload.achievements],
        },
    }


def _names_materially_differ(extracted: str | None, account_name: str) -> bool:
    """A name match is never identity verification — only a mismatch warning."""
    if not extracted or not account_name:
        return False
    return re.sub(r"\s+", " ", extracted).strip().casefold() != re.sub(r"\s+", " ", account_name).strip().casefold()


async def process_resume_upload(file: UploadFile, user: dict, repo: Repository) -> dict:
    """Validate, locally extract, structured-extract, and persist one resume.

    Raw bytes live only in a generated temporary file (deleted in finally); raw
    extracted text lives only in request memory. Only the structured draft and
    safe resume metadata are persisted.
    """
    _upload_limiter.check(user["id"])
    raw_name = file.filename or ""
    lowered = raw_name.lower()
    ext = next((e for e in ACCEPTED_TYPES if lowered.endswith(e)), None)
    if ext is None:
        await file.close()
        raise ResumeRejected(415, "unsupported_type", "Unsupported file type. Accepted types: PDF (.pdf) and DOCX (.docx).")
    if not _declared_mime_ok(file.content_type, ext):
        await file.close()
        raise ResumeRejected(415, "type_mismatch", "The declared file type does not match the file extension.")

    safe_name = sanitize_filename(raw_name, ext)
    tmp_path, size_bytes = await _stream_to_temp_file(file, ext)
    try:
        text, parser_version = _extract_text(tmp_path, ext)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        await file.close()

    # Local extraction first; the model step only ever sees the bounded text.
    if config.mock_mode():
        payload = mock_data.mock_resume_extraction(text)
        mock = True
    else:
        payload = generate_resume_extraction(text)  # ProviderConfigError/ModelOutputError -> 502 upstream
        mock = False

    run_id = secrets.token_hex(8)
    draft = build_extraction_draft(payload, run_id)
    record = repo.replace_extraction_draft(
        user["id"],
        run_id=run_id,
        file_name=safe_name,
        file_type=ACCEPTED_TYPES[ext],
        size_bytes=size_bytes,
        parser_version=parser_version,
        draft=draft,
        mock=mock,
        ttl_seconds=EXTRACTION_TTL_SECONDS,
    )
    return {
        "status": "ready",
        "mock": mock,
        "run_id": run_id,
        "resume": {
            "file_name": safe_name,
            "file_type": ACCEPTED_TYPES[ext],
            "size_bytes": size_bytes,
            "extraction_status": "extracted",
        },
        "parser_version": record["parser_version"],
        "schema_version": record["schema_version"],
        "created_at": record["created_at"],
        "expires_at": record["expires_at"],
        "name_mismatch": _names_materially_differ(payload.full_name, user.get("name", "")),
        "fields": draft["fields"],
    }
