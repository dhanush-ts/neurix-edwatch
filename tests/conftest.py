"""Fakes so the checks run offline and without an API key."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path

import pytest

from edwatch.config import Settings
from edwatch.llm import LLM, LLMError
from edwatch.models import RawItem


def make_item(title="Knowledge tracing for middle school algebra with LLM tutors",
              url="https://arxiv.org/abs/2612.01234v1", text=None, source="arxiv", **kw) -> RawItem:
    text = text if text is not None else (
        "We study knowledge tracing for grade 7 algebra students using an LLM tutor. "
        "On 1,200 students the model improves mastery prediction AUC from 0.71 to 0.78.")
    return RawItem(source=source, source_name=kw.pop("source_name", source), title=title, url=url,
                   text=text, published="2026-12-10T00:00:00+00:00", **kw)


def good_assessment(quote: str, **over) -> dict:
    a = {
        "item_type": "research",
        "summary": "The paper studies knowledge tracing for grade 7 algebra with an LLM tutor. It reports improved mastery prediction.",
        "evidence_quote": quote,
        "why_it_matters": "Mastery estimation drives which practice item NeuriX serves next.",
        "sub_scores": {"learner_fit": 3, "capability_fit": 3, "actionability": 1, "evidence": 2},
        "capabilities": ["mastery_evaluation"],
        "roadmap_idea": {"title": "Benchmark our mastery model", "description": "Re-run our mastery model on the paper's split.", "effort": "M"},
        "theme": "knowledge tracing",
        "confidence": "high",
        "insufficient_information": False,
        "injection_suspected": False,
    }
    a.update(over)
    return a


class FakeLLM(LLM):
    """Scripted replies. `script` is a list of strings/exceptions consumed per call;
    when empty, it answers with a valid assessment quoting the start of the source TEXT."""

    def __init__(self, script=None, analyst_reply=None):
        super().__init__(Settings())
        self.script = list(script or [])
        self.prompts: list[str] = []
        self.analyst_reply = analyst_reply

    def json_call(self, system, user, schema, *, effort="low", max_tokens=6000) -> str:
        self.prompts.append(user)
        self.usage.add(1000, 200)
        if self.script:
            nxt = self.script.pop(0)
            if isinstance(nxt, Exception):
                raise nxt
            return nxt
        m = re.search(r"TEXT: (.{20,60}?)[ .]", user)
        quote = m.group(1) if m else re.search(r"TITLE: (.{10,40})", user).group(1)
        return json.dumps(good_assessment(quote))

    async def tool_loop(self, system, user, tools, execute, schema, *, max_steps=6):
        trace = []
        out = await execute("search_past_items", {"query": "knowledge tracing"})
        trace.append({"tool": "search_past_items", "ok": out.get("ok", True)})
        if self.analyst_reply is not None:
            return self.analyst_reply, trace
        ids = re.findall(r'"id": "([0-9a-f]{16})"', user)
        return json.dumps({"headline": "Knowledge tracing work is worth a look this week.",
                           "top_picks": [{"item_id": ids[0], "recommendation": "Benchmark the mastery model on it."}],
                           "trend_note": ""}), trace


class FakeToolBox:
    """Stands in for the MCP connection: returns canned source results."""

    def __init__(self, items_by_tool: dict[str, list[RawItem]] | None = None, fail_tools=()):
        self.items_by_tool = items_by_tool or {}
        self.fail_tools = set(fail_tools)
        self.calls: list[tuple[str, dict]] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return None

    async def list_tools(self):
        from types import SimpleNamespace as NS
        return [NS(name=n, description="", inputSchema={"type": "object", "properties": {}})
                for n in ("search_past_items", "get_feedback_summary", "fetch_page_text")]

    async def call(self, name, args):
        self.calls.append((name, args))
        if name in self.fail_tools:
            return {"ok": False, "error": "HTTP 503 from example.org", "items": []}
        if name == "fetch_page_text":
            return {"ok": False, "error": "offline", "text": ""}
        if name == "search_past_items":
            return {"count": 0, "items": []}
        items = self.items_by_tool.get(name, [])
        return {"ok": True, "count": len(items), "items": [i.model_dump() for i in items]}


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    sources = tmp_path / "sources.toml"
    sources.write_text(
        '[arxiv]\nqueries=["q1"]\n[hackernews]\nqueries=["q"]\n[github]\nenabled=false\n'
        '[federal_register]\nenabled=false\n[[rss]]\nname="Feed"\nurl="https://example.org/rss"\n',
        encoding="utf-8")
    s = Settings()
    return replace(s, data_dir=tmp_path / "data", digest_dir=tmp_path / "digests", sources_file=sources,
                   llm_provider="fake", llm_model="fake-model", slack_webhook_url="", discord_webhook_url="",
                   min_score_in_digest=5, analyst_enabled=True)


__all__ = ["FakeLLM", "FakeToolBox", "make_item", "good_assessment", "LLMError"]
