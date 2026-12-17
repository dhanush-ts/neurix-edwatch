"""The Codex provider's analyst loop, without calling Codex."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from edwatch.llm import CodexLLM


def _codex(settings, events):
    llm = CodexLLM.__new__(CodexLLM)          # skip the PATH lookup for the codex binary
    llm.s, llm.exe, llm.captured = settings, "codex", {}
    from edwatch.llm import Usage
    llm.usage = Usage()

    def fake_run(prompt, schema, effort, extra=None, timeout=420):
        llm.captured["extra"] = extra or []
        return '{"ok": true}', events
    llm._run = fake_run
    return llm


def test_codex_preapproves_only_the_edwatch_mcp_server(settings):
    """`codex exec` uses approval policy "never": without this flag every MCP call fails."""
    llm = _codex(settings, [])
    tools = [SimpleNamespace(name="search_past_items"), SimpleNamespace(name="get_feedback_summary")]
    asyncio.run(llm.tool_loop("sys", "user", tools, None, {}))
    extra = " ".join(llm.captured["extra"])
    assert 'mcp_servers.edwatch.default_tools_approval_mode="approve"' in extra
    assert 'enabled_tools=["search_past_items", "get_feedback_summary"]' in extra


def test_codex_trace_marks_failed_tool_calls(settings):
    events = [
        {"type": "item.completed", "item": {"type": "mcp_tool_call", "tool": "search_past_items",
                                            "arguments": {"query": "kt"}, "status": "completed", "error": None}},
        {"type": "item.completed", "item": {"type": "mcp_tool_call", "tool": "get_feedback_summary",
                                            "arguments": {}, "status": "failed",
                                            "error": {"message": "requires approval"}}},
    ]
    _, trace = asyncio.run(_codex(settings, events).tool_loop("s", "u", [], None, {}))
    assert [(t["tool"], t["ok"]) for t in trace] == [("search_past_items", True), ("get_feedback_summary", False)]
