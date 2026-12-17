"""Fetchers for each real source. Each returns RawItems or raises SourceError.

These are plain functions so they are easy to test; the MCP server
(edwatch.mcp_server) is what exposes them as tools to the agent.
"""

from __future__ import annotations

import calendar
import logging
import re
from datetime import datetime, timedelta, timezone

import feedparser

from edwatch.models import RawItem
from edwatch.sources.http import SourceError, get
from edwatch.sources.text import clean_text, iso, parse_iso

log = logging.getLogger(__name__)


def _since(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def _recent(published: str | None, days: int) -> bool:
    dt = parse_iso(published)
    return dt is None or dt >= _since(days)  # undated items are kept; dedupe stops repeats


# --- arXiv -----------------------------------------------------------------

def search_arxiv(query: str, max_results: int = 40, days: int = 7) -> list[RawItem]:
    r = get("https://export.arxiv.org/api/query", params={
        "search_query": query, "start": 0, "max_results": max_results,
        "sortBy": "submittedDate", "sortOrder": "descending",
    }, timeout=60)  # arXiv's API is slow under load
    feed = feedparser.parse(r.content)
    if feed.bozo and not feed.entries:
        raise SourceError(f"arXiv returned unparseable feed: {feed.bozo_exception}")
    items = []
    for e in feed.entries:
        published = iso(_struct_to_dt(e.get("published_parsed")))
        if not _recent(published, days):
            continue
        items.append(RawItem(
            source="arxiv", source_name="arXiv", title=clean_text(e.get("title"), 300),
            url=e.get("link", ""), published=published, text=clean_text(e.get("summary")),
            authors=[a.get("name", "") for a in e.get("authors", [])][:8],
            kind_hint="research",
            signals={"category": e.get("arxiv_primary_category", {}).get("term", "")},
        ))
    return items


# --- Hacker News (Algolia API) ----------------------------------------------

def search_hackernews(query: str, days: int = 7, hits: int = 15) -> list[RawItem]:
    since = int(_since(days).timestamp())
    r = get("https://hn.algolia.com/api/v1/search_by_date", params={
        "query": query, "tags": "story", "hitsPerPage": hits,
        "numericFilters": f"created_at_i>{since},points>2",
    })
    items = []
    for h in r.json().get("hits", []):
        hn_url = f"https://news.ycombinator.com/item?id={h['objectID']}"
        items.append(RawItem(
            source="hackernews", source_name="Hacker News", title=clean_text(h.get("title"), 300),
            url=h.get("url") or hn_url, published=h.get("created_at"),
            text=clean_text(h.get("story_text")), kind_hint="tool",
            signals={"points": h.get("points") or 0, "comments": h.get("num_comments") or 0, "hn_url": hn_url},
        ))
    return items


# --- GitHub repository search ------------------------------------------------

def search_github(query: str, days: int = 7, per_query: int = 8, token: str = "") -> list[RawItem]:
    since = _since(days).date().isoformat()
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    r = get("https://api.github.com/search/repositories", headers=headers, params={
        "q": f"{query} created:>{since}", "sort": "stars", "order": "desc", "per_page": per_query,
    })
    items = []
    for repo in r.json().get("items", []):
        desc = repo.get("description") or ""
        topics = ", ".join(repo.get("topics") or [])
        items.append(RawItem(
            source="github", source_name="GitHub", title=repo["full_name"],
            url=repo["html_url"], published=repo.get("created_at"),
            text=clean_text(f"{desc} Topics: {topics}. Language: {repo.get('language') or 'n/a'}."),
            kind_hint="tool", signals={"stars": repo.get("stargazers_count", 0)},
        ))
    return items


# --- RSS / Atom feeds ----------------------------------------------------------

def fetch_rss(url: str, name: str, days: int = 7, kind_hint: str | None = None, limit: int = 40) -> list[RawItem]:
    r = get(url)
    feed = feedparser.parse(r.content)
    if feed.bozo and not feed.entries:
        raise SourceError(f"{name}: unparseable feed ({feed.bozo_exception})")
    items = []
    for e in feed.entries[:limit]:
        published = iso(_struct_to_dt(e.get("published_parsed") or e.get("updated_parsed")))
        if not _recent(published, days):
            continue
        body = e.get("summary") or ""
        if not body and e.get("content"):
            body = e["content"][0].get("value", "")
        items.append(RawItem(
            source="rss", source_name=name, title=clean_text(e.get("title"), 300),
            url=e.get("link", ""), published=published, text=clean_text(body),
            kind_hint=kind_hint,
        ))
    return items


# --- US Federal Register (government documents) -------------------------------

def search_federal_register(term: str, days: int = 7, per_page: int = 15) -> list[RawItem]:
    r = get("https://www.federalregister.gov/api/v1/documents.json", params={
        "conditions[term]": term, "order": "newest", "per_page": per_page,
        "conditions[publication_date][gte]": _since(days).date().isoformat(),
    })
    items = []
    for d in r.json().get("results", []):
        agencies = ", ".join(a.get("name", "") for a in d.get("agencies", []) if a)
        items.append(RawItem(
            source="federal_register", source_name="US Federal Register", title=clean_text(d.get("title"), 300),
            url=d.get("html_url", ""), published=d.get("publication_date"),
            text=clean_text(f"{d.get('type', '')} from {agencies}. {d.get('abstract') or ''}"),
            kind_hint="policy",
        ))
    return items


# --- Page text, used to enrich items whose feed gave no description -----------

def fetch_page_text(url: str, max_chars: int = 2500) -> str:
    r = get(url, timeout=15, retries=1)
    ctype = r.headers.get("content-type", "")
    if "html" not in ctype and "text" not in ctype:
        raise SourceError(f"not a text page ({ctype or 'unknown type'})")
    return article_text(r.text, max_chars)


_PARA = re.compile(r"<p[\s>].*?</p>", re.I | re.S)


def article_text(page_html: str, max_chars: int = 2500) -> str:
    """The article body, not the menus: join the page's real paragraphs, else fall back
    to all visible text."""
    paras = [clean_text(p, 2000) for p in _PARA.findall(page_html)]
    body = " ".join(p for p in paras if len(p) >= 60)
    return body[:max_chars] if len(body) >= 200 else clean_text(page_html, max_chars)


def _struct_to_dt(st) -> datetime | None:
    if not st:
        return None
    return datetime.fromtimestamp(calendar.timegm(st), tz=timezone.utc)
