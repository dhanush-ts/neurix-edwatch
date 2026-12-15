"""Talks to the real MCP server over stdio (no network needed for these tools)."""

import asyncio

from edwatch.mcp_client import ToolBox


def test_server_exposes_tools_and_resources():
    async def go():
        async with ToolBox() as tb:
            names = {t.name for t in await tb.list_tools()}
            ctx = await tb.read_resource("edwatch://product-context")
            past = await tb.call("search_past_items", {"query": "zzz-no-match", "limit": 3})
            bad = await tb.call("fetch_rss", {"url": "https://invalid.invalid/feed", "name": "bad"})
            return names, ctx, past, bad

    names, ctx, past, bad = asyncio.run(go())
    assert {"search_arxiv", "search_hackernews", "search_github", "fetch_rss",
            "search_federal_register", "fetch_page_text", "search_past_items", "get_feedback_summary"} <= names
    assert "Grades 6" in ctx
    assert past["count"] == 0
    assert bad["ok"] is False and bad["items"] == []  # source failure is data, not a crash
