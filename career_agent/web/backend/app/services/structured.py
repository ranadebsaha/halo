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


def _concise_validation_error(prefix: str, error: ValidationError) -> ModelOutputError:
    fields = sorted({".".join(str(part) for part in err["loc"]) for err in error.errors()})
    shown = ", ".join(fields[:8])
    suffix = f" (+{len(fields) - 8} more)" if len(fields) > 8 else ""
    return ModelOutputError(f"{prefix}: {shown}{suffix}. No record was changed; retry or continue manually.")


def parse_typed(raw: str, model: type[T], source_context: str) -> T:
    """Parse a model reply into a typed payload and enforce URL grounding on it."""
    data = extract_json_object(raw)
    try:
        payload = model.model_validate(data)
    except ValidationError as error:
        raise _concise_validation_error("Model output failed schema validation on", error) from error
    require_urls_grounded(payload.model_dump_json(), source_context)
    return payload


def normalize_diagnostic_result(data: dict[str, Any]) -> dict[str, Any]:
    """Reshape a model's diagnostic assessment onto the payload limits without
    adding facts: over-long lists are truncated to the schema caps, and an
    evidence list given as single-word fragments is rejoined into the phrase
    it came from."""
    normalized: dict[str, Any] = {}
    dimensions: list[dict[str, Any]] = []
    for item in _normalize_entries(data.get("dimensions")):
        evidence: list[str] = []
        raw_evidence = item.get("evidence")
        if isinstance(raw_evidence, list):
            for entry in raw_evidence:
                if isinstance(entry, list):
                    evidence.extend(_as_text(part) for part in entry if _as_text(part))
                elif _as_text(entry):
                    evidence.append(_as_text(entry))  # type: ignore[arg-type]
        if evidence and all(len(entry.split()) <= 2 for entry in evidence):
            evidence = [" ".join(evidence)]
        dimensions.append(
            {
                "key": _as_text(item.get("key")),
                "level": _as_text(item.get("level")),
                "evidence": evidence[:4],
            }
        )
    if dimensions:
        normalized["dimensions"] = dimensions
    paths: list[dict[str, Any]] = []
    for item in _normalize_entries(data.get("career_paths")):
        why = [_as_text(part) for part in item.get("why", []) if _as_text(part)] if isinstance(item.get("why"), list) else []
        gaps = (
            [_as_text(part) for part in item.get("evidence_gaps", []) if _as_text(part)]
            if isinstance(item.get("evidence_gaps"), list)
            else []
        )
        paths.append({"family": _as_text(item.get("family")), "why": why[:6], "evidence_gaps": gaps[:6]})
    normalized["career_paths"] = paths[:5]
    return normalized


def parse_diagnostic_result(raw: str, source_context: str) -> "DiagnosticResultPayload":
    from ..diagnostic_schemas import DiagnosticResultPayload

    data = normalize_diagnostic_result(extract_json_object(raw))
    try:
        payload = DiagnosticResultPayload.model_validate(data)
    except ValidationError as error:
        raise _concise_validation_error("Diagnostic assessment failed schema validation on", error) from error
    require_urls_grounded(payload.model_dump_json(), source_context)
    return payload


def _as_text(value: Any) -> str | None:
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, (int, float)):
        return str(value)
    return None


def _as_description(value: Any) -> str | None:
    if isinstance(value, list):
        parts = [_as_text(item) for item in value]
        joined = "; ".join(part for part in parts if part)
        return joined or None
    return _as_text(value)


def _https_or_none(value: Any) -> str | None:
    url = _as_text(value)
    if not url:
        return None
    if url.startswith("http://"):
        url = "https://" + url[len("http://"):]
    elif not url.startswith("https://"):
        url = "https://" + url.lstrip("/")
    return url


def _year_from(value: Any) -> str | None:
    text = _as_text(value)
    if not text:
        return None
    match = re.search(r"(?:19|20)\d{2}", text)
    return match.group(0) if match else None


def _pick(entry: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if entry.get(key) not in (None, ""):
            return entry[key]
    return None


def _normalize_entries(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def normalize_resume_extraction(data: dict[str, Any]) -> dict[str, Any]:
    """Map the field names a model naturally emits onto the strict extraction
    schema before validation. This only renames and reshapes values the model
    actually returned (company -> organization, cgpa -> grade, a technologies
    list -> one comma-joined string, a bare domain -> an HTTPS URL); it never
    adds a fact, and anything unmappable is dropped instead of guessed."""
    normalized: dict[str, Any] = {}

    for key in ("full_name", "location"):
        if _as_text(data.get(key)):
            normalized[key] = _as_text(data.get(key))

    level = _as_text(data.get("experience_level"))
    if level and level.lower() in {"fresher", "experienced"}:
        normalized["experience_level"] = level.lower()

    links: list[dict[str, Any]] = []
    raw_links = data.get("links")
    if isinstance(raw_links, list):
        for item in raw_links:
            if isinstance(item, str):
                url = _https_or_none(item)
                if url:
                    links.append({"label": "Link", "url": url})
            elif isinstance(item, dict):
                url = _https_or_none(_pick(item, "url", "link", "href"))
                if url:
                    links.append({"label": _as_text(_pick(item, "label", "name", "type")) or "Link", "url": url})
    if links:
        normalized["links"] = links

    education: list[dict[str, Any]] = []
    for item in _normalize_entries(data.get("education")):
        institution = _as_text(_pick(item, "institution", "name", "school", "university", "college"))
        if not institution:
            continue
        entry: dict[str, Any] = {"institution": institution}
        for out_key, in_keys in (
            ("degree", ("degree", "qualification")),
            ("branch", ("branch", "field", "major", "specialization")),
            ("grade", ("grade", "cgpa", "gpa", "score", "marks")),
        ):
            if _as_text(_pick(item, *in_keys)):
                entry[out_key] = _as_text(_pick(item, *in_keys))
        start_year = _year_from(_pick(item, "start_year", "start_date", "from"))
        end_year = _year_from(_pick(item, "end_year", "end_date", "to"))
        if start_year:
            entry["start_year"] = start_year
        if end_year:
            entry["end_year"] = end_year
        if _as_text(item.get("note")):
            entry["note"] = _as_text(item.get("note"))
        education.append(entry)
    if education:
        normalized["education"] = education

    experience: list[dict[str, Any]] = []
    for item in _normalize_entries(data.get("experience")):
        role = _as_text(_pick(item, "role", "title", "position"))
        organization = _as_text(_pick(item, "organization", "company", "employer", "organisation"))
        if not role or not organization:
            continue
        kind_text = f"{_as_text(_pick(item, 'kind', 'type')) or ''} {role}".lower()
        entry = {
            "kind": "internship" if "intern" in kind_text else "employment",
            "organization": organization,
            "role": role,
            "is_current": bool(item.get("is_current")) or (_as_text(item.get("end_date")) or "").lower() in {"present", "current"},
        }
        for out_key, in_keys in (
            ("location", ("location",)),
            ("start_date", ("start_date", "from", "start")),
            ("end_date", ("end_date", "to", "end")),
        ):
            text = _as_text(_pick(item, *in_keys))
            if text and text.lower() not in {"present", "current"}:
                entry[out_key] = text[:20]
        description = _as_description(_pick(item, "description", "responsibilities", "summary", "details"))
        if description:
            entry["description"] = description
        experience.append(entry)
    if experience:
        normalized["experience"] = experience

    skills: list[str] = []
    raw_skills = data.get("skills")
    if isinstance(raw_skills, list):
        for item in raw_skills:
            text = _as_text(item) if not isinstance(item, dict) else _as_text(_pick(item, "name", "skill", "value", "title"))
            if text:
                skills.append(text)
    elif _as_text(raw_skills):
        skills = [part.strip() for part in re.split(r"[,;]", str(raw_skills)) if part.strip()]
    if skills:
        normalized["skills"] = skills

    projects: list[dict[str, Any]] = []
    for item in _normalize_entries(data.get("projects")):
        title = _as_text(_pick(item, "title", "name"))
        if not title:
            continue
        entry = {"title": title}
        description = _as_description(_pick(item, "description", "summary", "details"))
        if description:
            entry["description"] = description
        technologies = _pick(item, "technologies", "tech_stack", "stack", "tools")
        tech_text = ", ".join(t for t in (_as_text(p) for p in technologies) if t) if isinstance(technologies, list) else _as_text(technologies)
        if tech_text:
            entry["technologies"] = tech_text
        if _https_or_none(_pick(item, "url", "link")):
            entry["url"] = _https_or_none(_pick(item, "url", "link"))
        projects.append(entry)
    if projects:
        normalized["projects"] = projects

    certifications: list[dict[str, Any]] = []
    for item in _normalize_entries(data.get("certifications")):
        title = _as_text(_pick(item, "title", "name"))
        if not title:
            continue
        entry = {"title": title}
        for out_key, in_keys in (("issuer", ("issuer", "organization", "provider", "issued_by")), ("issue_date", ("issue_date", "date", "year"))):
            if _as_text(_pick(item, *in_keys)):
                entry[out_key] = _as_text(_pick(item, *in_keys))
        if _https_or_none(_pick(item, "url", "link")):
            entry["url"] = _https_or_none(_pick(item, "url", "link"))
        certifications.append(entry)
    if certifications:
        normalized["certifications"] = certifications

    achievements: list[dict[str, Any]] = []
    for item in _normalize_entries(data.get("achievements")):
        title = _as_text(_pick(item, "title", "name"))
        if not title:
            continue
        entry = {"title": title}
        description = _as_description(_pick(item, "description", "field", "details", "summary"))
        if description:
            entry["description"] = description
        if _as_text(_pick(item, "date", "year")):
            entry["date"] = _as_text(_pick(item, "date", "year"))
        achievements.append(entry)
    if achievements:
        normalized["achievements"] = achievements

    return normalized


def parse_resume_extraction(raw: str) -> ResumeExtractionPayload:
    """Parse resume-extraction model output. Extraction URLs come from the
    resume text itself, so instead of source-context grounding the strict schema
    HTTPS-validates every URL field; model field-name variants are normalized
    first (see normalize_resume_extraction), and anything still invalid raises
    a concise ModelOutputError (surfaced as a clear recoverable 502)."""
    data = normalize_resume_extraction(extract_json_object(raw))
    try:
        return ResumeExtractionPayload.model_validate(data)
    except ValidationError as error:
        raise _concise_validation_error("Resume extraction failed schema validation on", error) from error
