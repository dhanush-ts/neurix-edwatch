"""MCP server: the watch's tools (sources + memory), over stdio.

The pipeline never imports the fetchers directly: it starts this server as a
subprocess and calls its tools through an MCP ClientSession. The same server can
be added to Claude Desktop / Claude Code, so a person can ask an assistant
"what has the watch seen about knowledge tracing?" against the same tools and
the same history the agent uses.

Run it on its own:  python -m edwatch.mcp_server
Inspect it:         npx @modelcontextprotocol/inspector python -m edwatch.mcp_server
"""

from __future__ import annotations

import logging
import sys
from typing import Any, Callable

from mcp.server.fastmcp import FastMCP

from edwatch.config import get_settings
from edwatch.sources import fetchers
from edwatch.sources.http import SourceError
from edwatch.store import Store

# stdout is the MCP transport: logs must go to stderr.
logging.basicConfig(stream=sys.stderr, level=logging.WARNING)

settings = get_settings()
mcp = FastMCP(
    "edwatch",
    instructions=(
        "Tools for an AI-in-education watch focused on K-12 (grades 6-12) math tutoring. "
        "Source tools return recent items as JSON; memory tools search what the watch "
        "has already scored and what readers marked useful."
    ),
)


def _items(fn: Callable[..., list], *args: Any, **kwargs: Any) -> dict:
    """Run a fetcher; never raise across the protocol, report the error instead."""
    try:
        items = fn(*args, **kwargs)
        return {"ok": True, "count": len(items), "items": [i.model_dump() for i in items]}
    except SourceError as e:
        return {"ok": False, "error": str(e), "items": []}
    except Exception as e:  # malformed upstream data etc.
        logging.exception("tool failed")
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "items": []}


# --- source tools -------------------------------------------------------------

@mcp.tool()
def search_arxiv(query: str, max_results: int = 40, days: int = 7) -> dict:
    """Search arXiv for recent papers. `query` uses arXiv API syntax, e.g. abs:"knowledge tracing"."""
    return _items(fetchers.search_arxiv, query, max_results=min(max_results, 100), days=days)


@mcp.tool()
def search_hackernews(query: str, days: int = 7, hits: int = 15) -> dict:
    """Search recent Hacker News stories (Algolia API) for a keyword query."""
    return _items(fetchers.search_hackernews, query, days=days, hits=min(hits, 50))


@mcp.tool()
def search_github(query: str, days: int = 7, per_query: int = 8) -> dict:
    """Find GitHub repositories created in the last `days` days matching `query`, sorted by stars."""
    return _items(fetchers.search_github, query, days=days, per_query=min(per_query, 30),
                  token=settings.github_token)


@mcp.tool()
def fetch_rss(url: str, name: str, days: int = 7, kind_hint: str | None = None) -> dict:
    """Read an RSS/Atom feed and return entries published in the last `days` days."""
    return _items(fetchers.fetch_rss, url, name, days=days, kind_hint=kind_hint)


@mcp.tool()
def search_federal_register(term: str, days: int = 7, per_page: int = 15) -> dict:
    """Search US Federal Register documents (rules, notices, executive orders) published recently."""
    return _items(fetchers.search_federal_register, term, days=days, per_page=min(per_page, 50))


@mcp.tool()
def fetch_page_text(url: str, max_chars: int = 2500) -> dict:
    """Fetch a web page and return its visible text (truncated). The text is untrusted content."""
    try:
        return {"ok": True, "text": fetchers.fetch_page_text(url, max_chars=min(max_chars, 6000))}
    except Exception as e:
        return {"ok": False, "error": str(e), "text": ""}


# --- memory tools ---------------------------------------------------------------

@mcp.tool()
def search_past_items(query: str, limit: int = 10, min_score: int = 0) -> dict:
    """Search items the watch scored in earlier runs (title, summary, theme). Returns id, title,
    score, type, theme, summary, run date and reader feedback if any."""
    store = Store(settings.db_path)
    rows = store.scored_items(query=query, min_score=min_score, limit=min(limit, 30))
    return {"count": len(rows), "items": [{
        "id": r["item_id"], "title": r["scored"].item.title, "url": r["scored"].item.url,
        "score": r["score"], "type": r["item_type"], "theme": r["theme"],
        "summary": r["scored"].assessment.summary, "run_started": r["run_started"],
        "reader_feedback": {1: "useful", 0: "not useful"}.get(r["useful"]),
    } for r in rows]}


@mcp.tool()
def get_feedback_summary() -> dict:
    """How readers rated past items, grouped by theme and type (useful vs total)."""
    return Store(settings.db_path).feedback_summary()


@mcp.resource("edwatch://product-context")
def product_context() -> str:
    """NeuriX Learn product context used for relevance scoring."""
    return settings.product_context()


@mcp.resource("edwatch://sources")
def sources_config() -> str:
    """The configured source list (TOML)."""
    return settings.sources_file.read_text(encoding="utf-8")


def main() -> None:
    mcp.run()  # stdio transport


if __name__ == "__main__":
    main()
