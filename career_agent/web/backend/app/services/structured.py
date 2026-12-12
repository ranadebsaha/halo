"""Typed parsing of live model output: strict JSON extraction, schema validation
against the endpoint payload models, and source-grounding checks. Malformed,
schema-invalid, or ungrounded model output raises ModelOutputError, which the app
maps to a clear 502 — a live endpoint never falls back to mock content."""

from __future__ import annotations

import json
import re
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from ..resume_schemas import ResumeExtractionPayload

_URL_RE = re.compile(r"https?://[^\s\"'<>)\]]+", re.IGNORECASE)
_QUOTED_RE = re.compile(r"[\"“](?P<dq>[^\"”]{3,})[\"”]|'(?P<sq>[^']{3,})'")


class ModelOutputError(RuntimeError):
    """Raised when live model output is malformed, invalid, or ungrounded."""


def extract_json_object(raw: str) -> dict[str, Any]:
    """Extract the single JSON object from a model reply, tolerating code fences."""
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ModelOutputError("Model output contains no JSON object.")
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError as error:
        raise ModelOutputError(f"Model output is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise ModelOutputError("Model output JSON is not an object.")
    return data


def extract_urls(text: str) -> set[str]:
    return {match.group(0).rstrip(".,;:") for match in _URL_RE.finditer(text)}


def require_urls_grounded(text: str, source_context: str) -> None:
    """Every URL the model cites must appear verbatim in the supplied source context."""
    for url in sorted(extract_urls(text)):
        if url not in source_context:
            raise ModelOutputError(f"Model output cites {url}, which is not in the supplied source context.")


def require_evidence_quoted(evidence: list[str], message: str) -> None:
    """Every triage evidence item must quote exact words from the supplied message."""
    lowered_message = message.lower()
    for item in evidence:
        spans = [match.group("dq") or match.group("sq") for match in _QUOTED_RE.finditer(item)]
        if not any(span.lower() in lowered_message for span in spans):
            raise ModelOutputError(f"Model evidence does not quote the supplied message: {item!r}")


T = TypeVar("T", bound=BaseModel)


def parse_typed(raw: str, model: type[T], source_context: str) -> T:
    """Parse a model reply into a typed payload and enforce URL grounding on it."""
    data = extract_json_object(raw)
    try:
        payload = model.model_validate(data)
    except ValidationError as error:
        raise ModelOutputError(f"Model output failed schema validation: {error}") from error
    require_urls_grounded(payload.model_dump_json(), source_context)
    return payload


def parse_resume_extraction(raw: str) -> ResumeExtractionPayload:
    """Parse resume-extraction model output. Extraction URLs come from the
    resume text itself, so instead of source-context grounding the strict schema
    HTTPS-validates every URL field; malformed or schema-invalid output raises
    ModelOutputError (surfaced as a clear recoverable 502)."""
    data = extract_json_object(raw)
    try:
        return ResumeExtractionPayload.model_validate(data)
    except ValidationError as error:
        raise ModelOutputError(f"Resume extraction failed schema validation: {error}") from error
