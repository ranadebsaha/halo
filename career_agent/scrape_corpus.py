"""Collect balanced, clean career sources into disjoint raw data splits."""

import argparse
import hashlib
import json
import os
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
TAVILY_MAX_RESULTS = 20
CATEGORIES = ("job", "event", "youtube_playlist", "nptel", "dsa_prep")
SEARCHES = {
    "job": (
        "site:jobs.lever.co junior software engineer OR data analyst OR machine learning engineer",
        "site:boards.greenhouse.io graduate software engineer OR data scientist",
        "site:jobs.ashbyhq.com new graduate software engineer OR AI engineer",
        "site:workatastartup.com/jobs software engineer OR data scientist",
        "site:wellfound.com/jobs entry level AI engineer OR software engineer",
        "site:linkedin.com/jobs/view graduate software engineer OR data analyst",
        "site:indeed.com/viewjob junior software engineer OR data scientist",
        "site:jobs.lever.co backend engineer OR frontend engineer OR full stack engineer entry level",
        "site:boards.greenhouse.io backend engineer OR frontend engineer OR software engineer I",
        "site:jobs.ashbyhq.com data engineer OR machine learning engineer OR graduate trainee",
        "site:workatastartup.com/jobs backend OR frontend OR full stack engineer",
        "site:wellfound.com/jobs SDE-1 OR software engineer I OR data engineer",
        "site:jobs.lever.co new grad software engineer OR developer trainee",
        "site:boards.greenhouse.io new graduate backend OR frontend OR machine learning",
        "site:jobs.ashbyhq.com entry level full stack OR platform engineer",
        "site:jobs.lever.co software engineer I OR SDE-1",
        "site:boards.greenhouse.io software engineer I OR graduate trainee",
        "site:jobs.ashbyhq.com frontend engineer entry level",
        "site:workatastartup.com/jobs data analyst OR data engineer",
        "site:wellfound.com/jobs machine learning engineer OR AI engineer",
        "site:jobs.lever.co full stack developer junior",
        "site:boards.greenhouse.io backend engineer new graduate",
        "site:jobs.ashbyhq.com data analyst graduate",
        "site:workatastartup.com/jobs frontend developer",
        "site:wellfound.com/jobs backend developer entry level",
        "site:jobs.lever.co data engineer junior",
        "site:boards.greenhouse.io AI engineer entry level",
        "site:jobs.ashbyhq.com software developer trainee",
        "site:workatastartup.com/jobs machine learning engineer",
        "site:wellfound.com/jobs full stack developer junior",
    ),
    "event": (
        "site:devpost.com hackathon apply",
        "site:unstop.com hackathons OR competitions apply",
        "site:devfolio.co hackathon apply",
        "site:lu.ma AI coding workshop seminar",
        "site:eventbrite.com online software engineering AI workshop seminar",
        "site:devpost.com hackathons AI OR web OR cloud OR data",
        "site:unstop.com hackathons AI OR web development OR data science",
        "site:devfolio.co hackathon AI OR blockchain OR web development",
        "site:lu.ma machine learning OR data engineering OR cloud workshop",
        "site:eventbrite.com hackathon AI OR web development OR cloud computing",
        "site:devpost.com hackathon student developer",
        "site:unstop.com competitions coding OR software engineering",
        "site:devpost.com hackathons artificial intelligence",
        "site:devpost.com hackathons cloud computing",
        "site:devpost.com hackathons web development",
        "site:unstop.com hackathons machine learning",
        "site:unstop.com competitions data science",
        "site:unstop.com workshops cloud computing",
        "site:devfolio.co hackathon machine learning",
        "site:devfolio.co hackathon web development",
        "site:lu.ma artificial intelligence workshop",
        "site:lu.ma web development workshop",
        "site:lu.ma cloud computing seminar",
        "site:eventbrite.com machine learning workshop",
        "site:eventbrite.com data science hackathon",
        "site:eventbrite.com web development workshop",
        "site:eventbrite.com cloud computing seminar",
    ),
    "nptel": (
        "site:onlinecourses.nptel.ac.in programming data structures course weeks",
        "site:onlinecourses.nptel.ac.in machine learning artificial intelligence course syllabus",
        "site:nptel.ac.in/courses computer science engineering programming syllabus",
        "site:onlinecourses.nptel.ac.in/e-learning/preview programming Python data structures algorithms",
        "site:onlinecourses.nptel.ac.in/e-learning/preview databases operating systems computer networks",
        "site:onlinecourses.nptel.ac.in/e-learning/preview artificial intelligence deep learning NLP",
        "site:onlinecourses.nptel.ac.in/e-learning/preview data science cloud computing cybersecurity",
        "site:onlinecourses.nptel.ac.in/noc preview computer science software engineering",
    ),
    "dsa_prep": (
        "site:leetcode.com/problemset data structures algorithms practice",
        "site:codeforces.com/problemset algorithms problems",
        "site:codechef.com/practice data structures algorithms",
        "site:geeksforgeeks.org data structures algorithms practice problems",
        "site:hackerrank.com/domains algorithms data structures practice",
        "site:interviewbit.com/practice programming interview questions",
        "site:leetcode.com/problemset array string tree graph dynamic programming",
        "site:leetcode.com/explore interview crash course",
        "site:codeforces.com/edu two pointers binary search graphs",
        "site:codechef.com/practice beginner data structures algorithms",
        "site:geeksforgeeks.org/practice arrays linked list tree graph",
        "site:geeksforgeeks.org/dsa dynamic programming greedy algorithms",
        "site:hackerrank.com/domains/tutorials/10-days-of-javascript JavaScript practice",
        "site:interviewbit.com/practice programming arrays strings graphs",
        "site:leetcode.com/problems tree traversal binary tree practice",
        "site:leetcode.com/problems graph BFS DFS shortest path practice",
        "site:leetcode.com/problems dynamic programming practice",
        "site:leetcode.com/problems binary search sorting practice",
        "site:leetcode.com/problems string hashmap sliding window practice",
        "site:leetcode.com/problems SQL database practice",
        "site:codeforces.com/problemset trees graphs dynamic programming",
        "site:codeforces.com/problemset binary search strings SQL",
        "site:codechef.com/problems trees graphs dynamic programming",
        "site:hackerrank.com/challenges SQL strings algorithms practice",
        "site:interviewbit.com/problems binary tree graphs practice",
        "site:interviewbit.com/courses/programming dynamic programming",
        "site:leetcode.com/problems linked-list stack queue practice",
        "site:leetcode.com/problems heap trie backtracking practice",
        "site:codeforces.com/problemset greedy math strings",
        "site:codechef.com/problems binary search strings",
        "site:geeksforgeeks.org/courses data structures algorithms",
        "site:hackerrank.com/challenges data structures trees graphs",
        "site:leetcode.com/problems union find graph practice",
        "site:codeforces.com/contest graph tree dynamic programming",
    ),
}
PLAYLIST_SEEDS = (
    "https://www.youtube.com/playlist?list=PL-osiE80TeTt2d9bfVyTiXJA-UTHn6WwU",
    "https://www.youtube.com/playlist?list=PLZHQObOWTQDMsr9K-rj53DwVRMYO3t5Yr",
    "https://www.youtube.com/playlist?list=PLUl4u3cNGP63EdVPNLG3ToM6LaEUuStEY",
    "https://www.youtube.com/playlist?list=PLA89DCFA6ADACE599",
    "https://www.youtube.com/playlist?list=PL5-da3qGB5ID7YYAqireYEew2mWVvgmj6",
    "https://www.youtube.com/playlist?list=PLhQjrBD2T383Xfn0zECHrOTpfOSlptPAB",
    "https://www.youtube.com/playlist?list=PLAqhIrjkxbuWI23v9cThsA9GvCAUhRvKZ",
    "https://www.youtube.com/playlist?list=PLZPZq0r_RZON1eaqfafTnEexRzuHbfZX8",
    "https://www.youtube.com/playlist?list=PLillGF-RfqbYhQsN5WMXy6VsDMKGadrJ-",
    "https://www.youtube.com/playlist?list=PL0Zuz27SZ-6M1J5I1w2-uZx36Qp6qhjG-",
)
NPTEL_SEEDS = (
    "https://onlinecourses.nptel.ac.in/noc21_cs21/preview",
    "https://onlinecourses.nptel.ac.in/noc22_cs29/preview",
    "https://onlinecourses.nptel.ac.in/noc23_cs18/preview",
    "https://onlinecourses.nptel.ac.in/noc24_cs54/preview",
    "https://onlinecourses.nptel.ac.in/noc24_cs60/preview",
    "https://onlinecourses.nptel.ac.in/noc26_cs01/preview",
    "https://onlinecourses.nptel.ac.in/noc26_cs02/preview",
    "https://onlinecourses.nptel.ac.in/e-learning/course/noc26_cs77",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc26_cs102",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc26_ee189",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc25_cs89",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc25_cs46",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc22_cs97",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc22_cs42",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc25_cs159",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc24_cs36",
    "https://onlinecourses.nptel.ac.in/noc25_cs137/preview",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc26_cs76",
    "https://onlinecourses.nptel.ac.in/e-learning/progress/noc26_cs99",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc26_ee53",
    "https://onlinecourses.nptel.ac.in/e-learning/course/noc26_cs156",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc25_cs81",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc25_cs88",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc25_cs78",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc25_cs15",
    "https://onlinecourses.nptel.ac.in/e-learning/preview/noc26_cs10",
    "https://onlinecourses.nptel.ac.in/noc21_cs44/preview",
)
PLAYLIST_SEARCHES = (
    "computer science full course playlist",
    "data structures algorithms course playlist",
    "machine learning course playlist",
    "data analytics Python course playlist",
    "CS50 computer science course playlist",
    "freeCodeCamp Python full course playlist",
    "freeCodeCamp JavaScript web development playlist",
    "freeCodeCamp SQL database course playlist",
    "Striver A2Z DSA course playlist",
    "data structures algorithms interview preparation playlist",
    "competitive programming Codeforces playlist",
    "Andrej Karpathy neural networks deep learning playlist",
    "StatQuest machine learning statistics playlist",
    "web development HTML CSS JavaScript React playlist",
    "Traversy Media full stack web development playlist",
    "Net Ninja React Node JavaScript playlist",
    "system design interview course playlist",
    "backend engineering APIs databases course playlist",
    "frontend development React TypeScript course playlist",
    "data engineering SQL ETL course playlist",
    "cloud computing DevOps Docker Kubernetes playlist",
    "computer networks operating systems DBMS playlist",
    "machine learning Python TensorFlow PyTorch playlist",
)
TECHNICAL_PLAYLIST_KEYWORDS = (
    "algorithm", "data structure", "python", "java", "c++", "javascript", "react", "machine learning",
    "deep learning", "neural", "calculus", "sql", "database", "system design", "computer science",
    "programming", "web development", "software", "coding", "discrete math", "operating system", "network",
    "cloud",
)
REJECTED_PLAYLIST_KEYWORDS = ("erotica", "audiobook", "rosary", "music video", "#shorts")
LINKED_IMAGE_MARKDOWN = re.compile(r"\[!\[[^\]]*]\([^)]*\)]\([^)]*\)")
IMAGE_MARKDOWN = re.compile(r"!\[[^\]]*]\([^)]*\)")
MARKDOWN_LINK = re.compile(r"\[([^\]]+)]\([^)]+\)")
HTML_IMAGE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
BASE64_DATA = re.compile(r"data:image/[^;]+;base64,[A-Za-z0-9+/=]+", re.IGNORECASE)
MARKDOWN_DECORATION = re.compile(r"(^|\s)[#>*_`~-]+(?=\s|$)")
NAV_WORDS = {"home", "about", "contact", "privacy", "terms", "login", "sign up", "menu", "search", "share", "sponsors", "judges"}
SIGNAL_WORDS = {"requirement", "qualification", "skill", "experience", "responsibil", "deadline", "date", "prize", "eligib", "apply", "syllabus", "week", "module", "course", "location", "duration", "algorithm", "data structure", "problem", "practice"}
BLOCKED_PATH_PARTS = ("/blog", "/tips", "/guide", "/article")
GERMAN_MARKERS = ("datenschutz", "alle akzeptieren", "cookie-einstellungen", "stellenbeschreibung", "jetzt bewerben")
DATE_PATTERN = re.compile(
    r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b|\b20\d{2}[-/]\d{1,2}[-/]\d{1,2}\b|\b\d{1,2}[-/]\d{1,2}[-/]20\d{2}\b",
    re.IGNORECASE,
)


def require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} is required in .env")
    return value


def clean_markdown(markdown: str, fallback: str = "") -> str:
    text = BASE64_DATA.sub("", markdown)
    text = HTML_IMAGE.sub("", text)
    text = LINKED_IMAGE_MARKDOWN.sub("", text)
    text = IMAGE_MARKDOWN.sub("", text)
    text = MARKDOWN_LINK.sub(r"\1", text)
    lines = []
    for raw_line in text.splitlines():
        line = MARKDOWN_DECORATION.sub(" ", raw_line)
        line = re.sub(r"\s+", " ", line).strip(" |\t")
        lowered = line.casefold().strip(":")
        if not line or lowered in NAV_WORDS or lowered in {"loading", "loading..."} or len(line) < 3:
            continue
        if line.count("|") > 8 or line.count("http") > 4:
            continue
        lines.append(line)
    prioritized = [line for line in lines if any(word in line.casefold() for word in SIGNAL_WORDS)]
    supporting = [line for line in lines if line not in prioritized]
    cleaned = "\n".join(prioritized + supporting)
    result = cleaned or fallback
    result = re.sub(r"loading(?:\.\.\.)?", "", result, flags=re.IGNORECASE)
    return result.strip()[:2200]


def is_allowed_url(category: str, url: str) -> bool:
    parsed = urlparse(url)
    host = parsed.netloc.casefold().removeprefix("www.")
    path = parsed.path.casefold().rstrip("/")
    root_is_event = category == "event" and host.endswith(".devpost.com") and host != "www.devpost.com"
    if (
        parsed.scheme not in {"http", "https"}
        or not host
        or (not path and not root_is_event)
        or any(part in path for part in BLOCKED_PATH_PARTS)
        or "[" in url
        or "]" in url
    ):
        return False
    if category == "job":
        return (
            (host == "jobs.lever.co" and len(path.split("/")) >= 3)
            or (host in {"boards.greenhouse.io", "job-boards.greenhouse.io"} and "/jobs/" in path)
            or (host == "jobs.ashbyhq.com" and len(path.split("/")) >= 3)
            or (host == "workatastartup.com" and path.startswith("/jobs/"))
            or (host == "wellfound.com" and path.startswith("/jobs/"))
            or (host.endswith("linkedin.com") and "/jobs/view/" in path)
            or (host.endswith("indeed.com") and path == "/viewjob" and "jk=" in parsed.query.casefold())
        )
    if category == "event":
        return (
            (host == "devpost.com" and path.startswith("/hackathons/"))
            or (host.endswith(".devpost.com") and host != "www.devpost.com")
            or (host == "unstop.com" and (path.startswith("/hackathons/") or path.startswith("/competitions/")))
            or (host == "devfolio.co" and "hackathon" in path)
            or (host == "lu.ma")
            or ("eventbrite." in host and "/e/" in path)
        )
    if category == "nptel":
        return (
            host in {"onlinecourses.nptel.ac.in", "archive.nptel.ac.in", "onlinecourses.swayam2.ac.in"}
            or (host == "nptel.ac.in" and path.startswith("/courses/"))
        )
    if category == "dsa_prep":
        return (
            (host == "leetcode.com" and (path.startswith("/problemset") or path.startswith("/explore") or path.startswith("/problems/")))
            or (host == "codeforces.com" and (path.startswith("/problemset") or path.startswith("/edu") or path.startswith("/contest/")))
            or (host == "codechef.com" and (path.startswith("/practice") or path.startswith("/learn") or path.startswith("/problems/")))
            or (host == "geeksforgeeks.org" and any(term in path for term in ("dsa", "practice", "explore", "coding", "interview")))
            or (host == "hackerrank.com" and (path.startswith("/domains") or path.startswith("/challenges/") or path.startswith("/skills-verification") or path.startswith("/interview")))
            or (host == "interviewbit.com" and (path.startswith("/practice") or path.startswith("/problems/") or path.startswith("/courses/programming")))
        )
    return True


def looks_english(text: str, metadata: dict) -> bool:
    language = str(metadata.get("language", "")).casefold()
    lowered = text.casefold()
    if language and not language.startswith("en"):
        return False
    return not any(marker in lowered for marker in GERMAN_MARKERS)


def tavily_search(client: httpx.Client, key: str, category: str, query: str, limit: int) -> list[dict]:
    response = client.post(
        "https://api.tavily.com/search",
        headers={"Authorization": f"Bearer {key}"},
        json={
            "query": query,
            "max_results": min(limit, TAVILY_MAX_RESULTS),
            "search_depth": "advanced",
            "include_raw_content": category == "nptel",
        },
    )
    if response.is_error:
        detail = response.text.replace(key, "[REDACTED]").replace("\n", " ")
        raise RuntimeError(f"Tavily rejected {category!r} query {query!r}: HTTP {response.status_code}: {detail[:500]}")
    return [
        {
            "category": category,
            "title": item.get("title", "").strip(),
            "url": item.get("url", "").strip(),
            "description": item.get("content", "").strip(),
            "raw_content": (item.get("raw_content") or "").strip(),
        }
        for item in response.json().get("results", [])
        if item.get("url") and item.get("title") and is_allowed_url(category, item["url"])
    ]


def nptel_seed_candidates() -> list[dict]:
    return [
        {
            "category": "nptel",
            "title": f"NPTEL course {url.rsplit('/', 2)[-2]}",
            "url": url,
            "description": "",
            "raw_content": "",
        }
        for url in NPTEL_SEEDS
    ]


def nptel_tavily_content(item: dict) -> str:
    content = clean_markdown(
        "\n".join(part for part in (item["title"], item.get("description", ""), item.get("raw_content", "")) if part)
    )
    return content if len(content) >= 40 else ""


def nptel_tavily_record(item: dict) -> dict | None:
    """Build a course record from Tavily when a dynamic course page cannot be scraped."""
    content = nptel_tavily_content(item)
    if not content or not looks_english(content, {}):
        return None
    if not any(word in content.casefold() for word in ("course", "syllabus", "week", "module", "lecture", "nptel", "swayam")):
        return None
    return {
        "category": "nptel",
        "title": item["title"],
        "url": item["url"],
        "description": content[:600],
        "content": content,
    }


def firecrawl_extract(client: httpx.Client, key: str, item: dict) -> dict | None:
    response = client.post(
        "https://api.firecrawl.dev/v1/scrape",
        headers={"Authorization": f"Bearer {key}"},
        json={"url": item["url"], "formats": ["markdown"], "onlyMainContent": True},
    )
    response.raise_for_status()
    data = response.json().get("data", {})
    metadata = data.get("metadata", {}) or {}
    markdown = data.get("markdown", "")
    if item["category"] == "nptel":
        content = clean_markdown("\n".join(part for part in (markdown, nptel_tavily_content(item)) if part))
        if len(content) < 80:
            content = nptel_tavily_content(item)
    else:
        content = clean_markdown(markdown, item.get("description", ""))
    if not content or not looks_english(content, metadata):
        return None
    if item["category"] == "job" and not any(word in content.casefold() for word in ("responsibil", "requirement", "qualification", "experience", "skills")):
        return None
    if item["category"] == "event" and not DATE_PATTERN.search(content):
        return None
    if item["category"] == "nptel" and not any(word in content.casefold() for word in ("course", "syllabus", "week", "module", "lecture", "nptel", "swayam")):
        return None
    if item["category"] == "dsa_prep" and not any(word in content.casefold() for word in ("algorithm", "data structure", "problem", "practice")):
        return None
    return {
        "category": item["category"],
        "title": metadata.get("title") or item["title"],
        "url": item["url"],
        "description": (nptel_tavily_content(item) if item["category"] == "nptel" else clean_markdown(item.get("description", "")))[:600],
        "content": content,
        **({"has_schedule": True} if item["category"] == "event" else {}),
    }


def run_yt_dlp(target: str) -> dict | None:
    result = subprocess.run(
        ["yt-dlp", target, "--flat-playlist", "--dump-single-json", "--no-warnings"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode or not result.stdout.strip():
        return None
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return None


def playlist_record(url: str) -> dict | None:
    payload = run_yt_dlp(url)
    if not payload:
        return None
    videos = []
    for fallback_index, entry in enumerate(payload.get("entries", [])[:15], 1):
        video_id = entry.get("id")
        video_url = entry.get("webpage_url") or entry.get("url")
        if video_id and (not video_url or not str(video_url).startswith("http")):
            video_url = f"https://www.youtube.com/watch?v={video_id}"
        if not video_url or not entry.get("title"):
            continue
        videos.append(
            {
                "video_index": entry.get("playlist_index") or fallback_index,
                "title": entry["title"],
                "url": video_url,
                "duration": entry.get("duration"),
            }
        )
    title = payload.get("title") or ""
    description = clean_markdown(payload.get("description", ""))
    playlist_text = f"{title}\n{description}".casefold()
    if (
        len(videos) < 5
        or not any(keyword in playlist_text for keyword in TECHNICAL_PLAYLIST_KEYWORDS)
        or any(keyword in playlist_text for keyword in REJECTED_PLAYLIST_KEYWORDS)
    ):
        return None
    playlist_url = payload.get("webpage_url") or payload.get("original_url") or url
    return {
        "category": "youtube_playlist",
        "title": title,
        "url": playlist_url,
        "description": description,
        "videos": videos[:15],
    }


def youtube_playlists(limit: int) -> list[dict]:
    records = []
    for url in PLAYLIST_SEEDS:
        record = playlist_record(url)
        if record:
            records.append(record)
        if len(records) >= limit:
            break
    return records


def unique(items: list[dict]) -> list[dict]:
    seen_urls, seen_titles, result = set(), set(), []
    for item in items:
        url = item.get("url", "").casefold()
        title = item.get("title", "").casefold()
        if url and title and url not in seen_urls and title not in seen_titles:
            seen_urls.add(url)
            seen_titles.add(title)
            result.append(item)
    return result


def stratified_split(items: list[dict], limit: int) -> tuple[list[dict], list[dict]]:
    grouped = defaultdict(list)
    for item in unique(items):
        grouped[item["category"]].append(item)
    counts = {category: len(grouped[category]) for category in CATEGORIES}
    if min(counts.values()) < 2:
        raise RuntimeError(f"every category needs at least 2 unique records for a stratified split; got {counts}")
    train, evaluation = [], []
    for category in CATEGORIES:
        records = grouped[category]
        records.sort(key=lambda item: hashlib.sha256(f"{category}:{item['url']}".encode()).hexdigest())
        records = records[:limit]
        eval_count = max(1, round(len(records) * 0.15))
        evaluation.extend(records[:eval_count])
        train.extend(records[eval_count:])
    return train, evaluation


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=100, help="Maximum records to retain per category.")
    args = parser.parse_args()
    if args.limit < 2:
        parser.error("--limit must be at least 2 so every category reaches both splits")
    load_dotenv(ROOT.parent / ".env")
    tavily_key, firecrawl_key = require("TAVILY_API_KEY"), require("FIRECRAWL_API_KEY")
    items = []
    with httpx.Client(timeout=45) as client:
        for category, queries in SEARCHES.items():
            searched = [item for query in queries for item in tavily_search(client, tavily_key, category, query, args.limit)]
            candidates = unique([*nptel_seed_candidates(), *searched] if category == "nptel" else searched)
            for item in candidates:
                try:
                    extracted = firecrawl_extract(client, firecrawl_key, item)
                except httpx.HTTPError:
                    extracted = nptel_tavily_record(item) if category == "nptel" else None
                if not extracted and category == "nptel":
                    extracted = nptel_tavily_record(item)
                if extracted:
                    items.append(extracted)
                if sum(record["category"] == category for record in items) >= args.limit:
                    break
    items.extend(youtube_playlists(args.limit))
    unique_items = unique(items)
    counts = {category: sum(item["category"] == category for item in unique_items) for category in CATEGORIES}
    print("collected unique per category:", counts)
    train, evaluation = stratified_split(unique_items, args.limit)
    train_urls = {item["url"].casefold() for item in train}
    eval_urls = {item["url"].casefold() for item in evaluation}
    train_titles = {item["title"].casefold() for item in train}
    eval_titles = {item["title"].casefold() for item in evaluation}
    if train_urls & eval_urls or train_titles & eval_titles:
        raise RuntimeError("raw split has URL/title overlap")
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / "train_corpus.json").write_text(json.dumps(train, indent=2, ensure_ascii=False), encoding="utf-8")
    (RAW / "eval_corpus.json").write_text(json.dumps(evaluation, indent=2, ensure_ascii=False), encoding="utf-8")
    train_counts = {category: sum(item["category"] == category for item in train) for category in CATEGORIES}
    eval_counts = {category: sum(item["category"] == category for item in evaluation) for category in CATEGORIES}
    print(f"wrote train {train_counts} and eval {eval_counts}")


if __name__ == "__main__":
    main()
