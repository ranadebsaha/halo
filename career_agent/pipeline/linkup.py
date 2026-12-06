"""Small, dependency-free Linkup Search client used by the collection stage.

This module deliberately uses only the ordinary Search API.  Pause and Rewind
credentials are retained for a future, documented reproducibility stage; they
are not guessed as Search API credentials or endpoints.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx


SEARCH_URL = "https://api.linkup.so/v1/search"


@dataclass(frozen=True)
class SourceRecord:
    """Minimal durable provenance for a collected public source."""

    query: str
    url: str
    title: str
    snippet: str
    provider: str = "linkup"

    def as_dict(self) -> dict[str, str]:
        return {
            "query": self.query,
            "url": self.url,
            "title": self.title,
            "snippet": self.snippet,
            "provider": self.provider,
        }


def normalize_search_results(query: str, payload: dict[str, Any]) -> list[SourceRecord]:
    """Accept Linkup's documented search-result shape without retaining raw pages."""

    candidates = payload.get("results") or payload.get("searchResults") or []
    if not isinstance(candidates, list):
        raise ValueError("Linkup response has no list of search results")
    records: list[SourceRecord] = []
    seen: set[str] = set()
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        url = candidate.get("url")
        if not isinstance(url, str) or not url.startswith(("https://", "http://")) or url in seen:
            continue
        seen.add(url)
        title = candidate.get("name") or candidate.get("title") or "Untitled source"
        snippet = candidate.get("content") or candidate.get("snippet") or candidate.get("description") or ""
        records.append(SourceRecord(query=query, url=url, title=str(title), snippet=str(snippet)))
    return records


def search(client: httpx.Client, api_key: str, query: str, max_results: int) -> list[SourceRecord]:
    """Run one live search.  Callers own retry, budgets, and artifact writing."""

    response = client.post(
        SEARCH_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"q": query, "depth": "standard", "outputType": "searchResults", "maxResults": max_results},
    )
    response.raise_for_status()
    return normalize_search_results(query, response.json())
