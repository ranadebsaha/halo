"""Live job discovery (Task 22): search the web for real postings, then rank
them against the user's own recorded profile.

Two separate stages, as the product story requires. First a search provider
(Tavily) collects candidates from across the web — official employer career
pages, job boards, and other listings its index covers. Nothing is scraped
from a site whose terms forbid it: the provider returns indexed results and
the user opens the posting at its source. Second, a provenance gate drops
non-HTTPS, duplicate, and known repost/aggregator results, classifies each
survivor (official career page, job board, or web), and only then is each
posting scored against the reviewed profile.

The score is evidence coverage: of the skills a posting's own text mentions
(from a known lexicon), how many the user's profile records. It is never a
hiring or selection probability. No posting is invented: without a search
key the route fails clearly, and every shown job links to its real source.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx

from .. import config
from ..db.repository import Repository
from .diagnostic import CAREER_PATHS
from .jobs import _tokens

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
MAX_QUERIES = 5
RESULTS_PER_QUERY = 8
MAX_JOBS = 20

# How each known career family is actually advertised in postings, so a goal
# like "Software Engineering" also finds SDE and full-stack listings, and a
# particular goal ("Google SDE", "ISRO engineer") is searched as written.
ROLE_SEARCH_TERMS: dict[str, list[str]] = {
    "Software Engineering": ["Software Development Engineer", "Software Engineer", "SDE", "Full Stack Developer", "Backend Developer"],
    "Data & Analytics": ["Data Analyst", "Data Scientist", "Analytics Engineer"],
    "Product Management": ["Product Manager", "Associate Product Manager"],
    "Design (UX/UI)": ["UX Designer", "UI Designer", "Product Designer"],
    "Cybersecurity": ["Cybersecurity Analyst", "Security Engineer", "SOC Analyst"],
    "Quality Assurance & Testing": ["QA Engineer", "Software Test Engineer", "SDET"],
    "Technical Sales & Solutions": ["Solutions Engineer", "Technical Sales Engineer", "Pre-sales Engineer"],
}

# Repost/aggregator domains rejected by the pipeline's provenance gate.
UNTRUSTED_DOMAINS = {
    "clcoding.com",
    "coursejoiner.com",
    "freshershunt.in",
    "geeksprep.com",
    "jobsnet.in",
    "studentsbizz.com",
}

JOB_BOARD_HINTS = (
    "linkedin.",
    "indeed.",
    "naukri.",
    "internshala.",
    "cutshort.",
    "wellfound.",
    "angel.",
    "glassdoor.",
    "monster.",
    "foundit.",
    "shine.",
    "timesjobs.",
    "unstop.",
    "hirist.",
    "instahyre.",
)

# Applicant-tracking hosts whose /jobs/<slug> pages are always one posting.
ATS_HINTS = (
    "greenhouse.io",
    "lever.co",
    "ashbyhq.com",
    "workable.com",
    "myworkdayjobs.com",
    "smartrecruiters.com",
    "recruitee.com",
    "workday",
)

SOCIAL_HOSTS = ("facebook.com", "instagram.com", "youtube.com", "twitter.com", "x.com", "t.me")

# A page is a listing, not a posting, when its title sells the index itself.
LISTING_TITLE_MARKERS = (
    "jobs in ",
    "job vacancies",
    "latest jobs",
    "latest job",
    "jobs at a glance",
    "walk-in jobs in",
    "job openings in ",
    "jobs, bpo jobs",
    "job assistance",
    "training",
    "course",
)

ROLE_TITLE_HINTS = (
    "engineer", "developer", "sde", "analyst", "scientist", "designer",
    "manager", "architect", "consultant", "intern", "trainee", "specialist",
    "programmer", "administrator", "executive", "associate",
)


def _is_specific_posting(title: str, url: str, snippet: str) -> bool:
    """Accept only a single job posting: a direct post with its own details,
    never a listing/search/category page, a course, or an expired notice."""
    lowered_title = title.lower()
    host = _host(url)
    parsed = urlparse(url)
    path = parsed.path.lower()
    if any(host == social or host.endswith(f".{social}") for social in SOCIAL_HOSTS):
        return False
    if "expired" in snippet.lower()[:200] or "expired" in lowered_title:
        return False
    if any(marker in lowered_title for marker in LISTING_TITLE_MARKERS):
        return False
    if re.search(r"\b\d{2,}\s+(latest\s+)?(jobs|vacancies|openings)\b", lowered_title):
        return False
    if not any(hint in lowered_title for hint in ROLE_TITLE_HINTS):
        return False
    segments = [segment for segment in path.split("/") if segment]
    if any(hint in host for hint in ATS_HINTS):
        return len(segments) >= 1
    if "viewjob" in path or "/job-details" in path or "/job_details" in path:
        return True
    for index, segment in enumerate(segments):
        if segment in {"job", "jobs", "careers", "career", "opening", "openings", "position", "positions", "vacancy"}:
            rest = segments[index + 1 :]
            # /jobs/<a-real-slug> is a posting; /jobs or /jobs/<short> is an index
            return bool(rest) and len(rest[0]) >= 8
    if re.search(r"[/_-]\d{4,}(\b|[/_-])", path) and ("job" in path or "career" in path or "opening" in path):
        return True
    return False


def _apply_channel(url: str, snippet: str) -> dict:
    """Where the candidate actually applies, stated plainly: the company's
    own career page, a named third-party platform, or an email address the
    posting itself publishes."""
    email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", snippet)
    if email_match:
        email = email_match.group(0)
        return {"apply_kind": "email", "apply_url": f"mailto:{email}", "apply_label": f"Apply by email: {email}"}
    kind = _source_kind(url)
    host = _host(url).removeprefix("www.")
    if kind == "official":
        return {"apply_kind": "company_career_page", "apply_url": url, "apply_label": f"Apply on the company career page ({host})"}
    if kind == "job_board":
        return {"apply_kind": "job_board", "apply_url": url, "apply_label": f"Apply via {host}"}
    return {"apply_kind": "posting_page", "apply_url": url, "apply_label": f"Apply at {host}"}


def _organization_of(title: str, url: str) -> str:
    """The hiring company as the posting itself names it, else the host."""
    for separator in (" at ", " @ ", " — ", " – ", " | ", " - "):
        if separator in title:
            tail = title.rsplit(separator, 1)[-1].strip()
            cleaned = re.sub(r"\b(careers|jobs|hiring|apply now)\b", "", tail, flags=re.IGNORECASE).strip(" -|")
            if 2 <= len(cleaned) <= 80:
                return cleaned
    host = _host(url).removeprefix("www.")
    root = host.split(".")[0]
    return root.capitalize() if root else host


class JobSearchNotConfigured(RuntimeError):
    """Raised when no web-search provider key is configured server-side."""


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


def _source_kind(url: str) -> str:
    host = _host(url)
    path = urlparse(url).path.lower()
    if any(hint in host for hint in JOB_BOARD_HINTS):
        return "job_board"
    if any(hint in host for hint in ATS_HINTS):
        return "official"
    # An official career page lives on the employer's own site under a
    # careers/jobs path; anything else is a plain web result, never
    # dressed up as an official page.
    if "careers" in host or "/careers/" in path or "/career/" in path:
        return "official"
    return "web"


def _is_untrusted(url: str) -> bool:
    host = _host(url)
    return any(host == domain or host.endswith(f".{domain}") for domain in UNTRUSTED_DOMAINS)


def _skill_lexicon(profile_skills: list[str]) -> list[str]:
    terms = {skill.lower() for skill in profile_skills}
    for path in CAREER_PATHS:
        terms.update(path["keywords"])
    terms.update(
        {
            "react", "node", "django", "flask", "fastapi", "mongodb", "postgresql", "mysql",
            "aws", "docker", "kubernetes", "git", "github", "rest", "api", "testing",
            "machine learning", "data analysis", "excel", "power bi", "figma",
        }
    )
    return sorted(terms, key=len, reverse=True)


def _mentioned_skills(text: str, lexicon: list[str]) -> list[str]:
    lowered = f" {text.lower()} "
    found: list[str] = []
    for term in lexicon:
        pattern = re.escape(term)
        if re.search(rf"(?<![a-z0-9+#.]){pattern}(?![a-z0-9+#.])", lowered):
            found.append(term)
    return found


def discover_jobs(repo: Repository, user_id: int, role: str | None) -> dict:
    api_key = config.tavily_api_key()
    if not api_key:
        raise JobSearchNotConfigured(
            f"Job search is not configured: set {config.TAVILY_API_KEY_ENV} in the backend .env and restart the backend. "
            "No jobs are shown without a real search provider."
        )

    profile = repo.get_reviewed_profile(user_id)
    targets = repo.list_targets(user_id)
    skills = [s["value"] for s in profile["skills"]]
    target_roles = [t["value"] for t in targets if t["kind"] == "role"] or list(profile["target_roles"])
    companies = [t["value"] for t in targets if t["kind"] == "company"] or list(profile["target_companies"])
    goal = (profile["goal"] or "").strip() or None
    # A full postal address in the query drowns results in local listing
    # pages; search by the first place name, plus a remote variant.
    location = (profile["location"] or "").split(",")[0].strip()

    roles = list(dict.fromkeys(([role] if role else []) + target_roles + ([goal] if goal else [])))[:3]
    if not roles:
        roles = ["Software Engineer"]
    primary = roles[0]
    search_terms = ROLE_SEARCH_TERMS.get(primary, [primary])
    queries: list[str] = []
    # The goal as written first (covers "Google SDE" / "ISRO engineer"), then
    # the ways that role is advertised, across private, government, and
    # fresher listings — the user never has to type a query themselves.
    queries.append(f"{primary} jobs {location or 'India'} apply")
    queries.append(f"{primary} remote jobs India apply")
    for term in search_terms[:2]:
        if term.lower() != primary.lower():
            queries.append(f"{term} jobs {location or 'India'} fresher apply")
    queries.append(f"{primary} government jobs India apply")
    for company in companies[:2]:
        queries.append(f"{company} careers {search_terms[0]} jobs apply")
    queries = list(dict.fromkeys(queries))[:MAX_QUERIES]

    candidates: dict[str, dict] = {}
    for query in queries:
        try:
            response = httpx.post(
                TAVILY_SEARCH_URL,
                headers={"Authorization": f"Bearer {api_key}"},
                json={"query": query, "max_results": RESULTS_PER_QUERY, "search_depth": "basic"},
                timeout=30.0,
            )
            response.raise_for_status()
            results = response.json().get("results", [])
        except (httpx.HTTPError, ValueError) as error:
            raise RuntimeError(f"Job search provider request failed: {type(error).__name__}") from error
        for item in results:
            url = (item.get("url") or "").strip()
            title = (item.get("title") or "").strip()
            snippet = (item.get("content") or "").strip()
            if not url.startswith("https://") or not title or _is_untrusted(url):
                continue
            if not _is_specific_posting(title, url, snippet):
                continue  # listing pages, courses, social posts, expired notices
            canonical = url.split("#")[0].rstrip("/")
            if canonical in candidates:
                continue
            clean_snippet = re.sub(r"#+\s*", "", snippet)
            clean_snippet = re.sub(r"\s+", " ", clean_snippet).strip()[:600]
            candidates[canonical] = {
                "title": title[:300],
                "url": url,
                "snippet": clean_snippet,
                "organization": _organization_of(title, url),
                "published_date": (item.get("published_date") or "")[:20],
                "query": query,
            }

    lexicon = _skill_lexicon(skills)
    profile_terms = {skill.lower() for skill in skills}
    jobs: list[dict] = []
    for candidate in candidates.values():
        text = f"{candidate['title']} {candidate['snippet']}"
        mentioned = _mentioned_skills(text, lexicon)
        matched = [skill for skill in skills if skill.lower() in mentioned]
        if skills and not matched:
            continue  # nothing in this posting touches the user's profile
        missing = [term for term in mentioned if term not in profile_terms][:10]
        match_percent = round(100 * len(matched) / len(mentioned)) if mentioned else 0
        jobs.append(
            {
                **candidate,
                **_apply_channel(candidate["url"], candidate["snippet"]),
                "source_host": _host(candidate["url"]),
                "source_kind": _source_kind(candidate["url"]),
                "matched_skills": matched,
                "missing_skills": missing,
                "skills_mentioned": len(mentioned),
                "match_percent": match_percent,
            }
        )
    kind_order = {"official": 0, "job_board": 1, "web": 2}
    jobs.sort(key=lambda job: (-job["match_percent"], kind_order[job["source_kind"]], job["title"].lower()))

    return {
        "jobs": jobs[:MAX_JOBS],
        "queries": queries,
        "provider": "tavily",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "note": (
            "Real postings found on the web just now, official career pages first. The match score is "
            "evidence coverage — of the skills each posting names, how many your profile records — "
            "never a hiring chance. Open a posting at its source before applying."
        ),
    }
