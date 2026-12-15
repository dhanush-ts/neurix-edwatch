"""MCP client side: start the edwatch server over stdio and call its tools."""

from __future__ import annotations

import json
import logging
import os
import sys
from contextlib import AsyncExitStack
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from edwatch.config import ROOT

log = logging.getLogger(__name__)


class ToolBox:
    """A live connection to the edwatch MCP server.

    Usage:
        async with ToolBox() as tb:
            tools = await tb.list_tools()
            result = await tb.call("search_arxiv", {"query": "..."})
    """

    def __init__(self, command: str | None = None, args: list[str] | None = None):
        self.params = StdioServerParameters(
            command=command or sys.executable,
            args=args or ["-m", "edwatch.mcp_server"],
            cwd=str(ROOT),
            env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONIOENCODING": "utf-8"},
        )
        self._stack = AsyncExitStack()
        self.session: ClientSession | None = None
        self.calls: list[dict] = []  # audit trail: which tools ran, ok or not

    async def __aenter__(self) -> "ToolBox":
        read, write = await self._stack.enter_async_context(stdio_client(self.params))
        self.session = await self._stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        return self

    async def __aexit__(self, *exc) -> None:
        await self._stack.aclose()

    async def list_tools(self):
        assert self.session
        return (await self.session.list_tools()).tools

    async def read_resource(self, uri: str) -> str:
        assert self.session
        res = await self.session.read_resource(uri)
        return "".join(getattr(c, "text", "") for c in res.contents)

    async def call(self, name: str, arguments: dict[str, Any]) -> dict:
        """Call a tool and decode its JSON result. Protocol errors become {"ok": False}."""
        assert self.session
        try:
            res = await self.session.call_tool(name, arguments)
        except Exception as e:
            log.warning("MCP call %s failed: %s", name, e)
            self.calls.append({"tool": name, "ok": False, "error": str(e)})
            return {"ok": False, "error": str(e), "items": []}
        data = _decode(res)
        ok = not res.isError and data.get("ok", True)
        self.calls.append({"tool": name, "args": arguments, "ok": ok, "error": data.get("error")})
        return data


def _decode(res) -> dict:
    if res.structuredContent:
        sc = res.structuredContent
        return sc.get("result", sc) if isinstance(sc, dict) and set(sc) == {"result"} else sc
    text = "".join(getattr(c, "text", "") for c in res.content)
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else {"result": data}
    except json.JSONDecodeError:
        return {"ok": not res.isError, "error": text if res.isError else None, "text": text}
