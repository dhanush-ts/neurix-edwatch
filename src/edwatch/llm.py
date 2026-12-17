"""LLM providers behind one small interface.

* `anthropic` (default): Claude via the Anthropic SDK, with JSON-schema structured
  outputs, prompt caching on the (stable) system prompt and server-side refusal
  fallbacks.
* `openai`: any OpenAI-compatible endpoint (Groq, Gemini's OpenAI endpoint,
  OpenRouter, Ollama...). Useful for free tiers. JSON mode + schema in the prompt.

Both return raw text; callers validate it with pydantic (see scoring.py), so a
provider that ignores the schema still cannot push malformed data downstream.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import threading
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from edwatch.config import Settings

log = logging.getLogger(__name__)

ToolExecutor = Callable[[str, dict], Awaitable[dict]]

# Models that accept the server-side refusal fallback parameter.
_FALLBACK_MODELS = {"claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}
_FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LLMError(RuntimeError):
    """A call failed in a way retrying this item will not fix right now."""


class LLMFatalError(LLMError):
    """Configuration problem (bad key, unknown model): stop the run."""


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    calls: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add(self, inp: int, out: int, cache_read: int = 0) -> None:
        with self._lock:
            self.input_tokens += inp
            self.output_tokens += out
            self.cache_read_tokens += cache_read
            self.calls += 1

    def cost_usd(self, price_in: float, price_out: float) -> float:
        # cache reads bill at ~10% of input on Claude; count them separately.
        return (self.input_tokens * price_in + self.cache_read_tokens * price_in * 0.1
                + self.output_tokens * price_out) / 1_000_000

    def as_dict(self) -> dict:
        return {"calls": self.calls, "input_tokens": self.input_tokens,
                "cache_read_tokens": self.cache_read_tokens, "output_tokens": self.output_tokens}


@dataclass
class ToolSpec:
    name: str
    description: str
    input_schema: dict


def extract_json(text: str) -> Any:
    """Parse JSON from a model reply, tolerating code fences or a sentence around it."""
    t = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if fence:
        t = fence.group(1).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        start, end = t.find("{"), t.rfind("}")
        if start != -1 and end > start:
            return json.loads(t[start:end + 1])  # may raise: caller handles
        raise


class LLM:
    def __init__(self, settings: Settings):
        self.s = settings
        self.usage = Usage()

    # Implemented by subclasses ------------------------------------------------
    def json_call(self, system: str, user: str, schema: dict, *, effort: str = "low",
                  max_tokens: int = 6000) -> str:
        raise NotImplementedError

    async def tool_loop(self, system: str, user: str, tools: list[ToolSpec], execute: ToolExecutor,
                        schema: dict, *, max_steps: int = 6) -> tuple[str, list[dict]]:
        raise NotImplementedError


class AnthropicLLM(LLM):
    def __init__(self, settings: Settings):
        super().__init__(settings)
        import anthropic

        self._anthropic = anthropic
        # api_key=None lets the SDK use ANTHROPIC_API_KEY or an `ant auth login` profile.
        self.client = anthropic.Anthropic(api_key=settings.llm_api_key or None, max_retries=4, timeout=120)
        self._use_format = True

    def _create(self, **kw):
        a = self._anthropic
        if self.s.model in _FALLBACK_MODELS:
            kw["betas"] = [_FALLBACK_BETA]
            kw["fallbacks"] = "default"
        try:
            resp = self.client.beta.messages.create(model=self.s.model, **kw)
        except a.AuthenticationError as e:
            raise LLMFatalError("Anthropic rejected the credentials: set LLM_API_KEY or ANTHROPIC_API_KEY "
                                "(or run `ant auth login`).") from e
        except a.NotFoundError as e:
            raise LLMFatalError(f"Model {self.s.model!r} not found: check LLM_MODEL.") from e
        except a.BadRequestError as e:
            if "output_config" in str(e) or "format" in str(e):
                if self._use_format:
                    log.warning("Provider rejected structured output format; falling back to prompt-only JSON")
                    self._use_format = False
                raise LLMError(f"bad request: {e.message}") from e
            raise LLMError(f"bad request: {e.message}") from e
        except a.RateLimitError as e:
            raise LLMError("rate limited after retries") from e
        except (a.APIStatusError, a.APIConnectionError) as e:
            raise LLMError(f"API error: {e}") from e
        u = resp.usage
        self.usage.add(u.input_tokens + (u.cache_creation_input_tokens or 0), u.output_tokens,
                       u.cache_read_input_tokens or 0)
        if resp.stop_reason == "refusal":
            raise LLMError("model declined the request")
        if resp.stop_reason == "max_tokens":
            raise LLMError("reply hit max_tokens before finishing")
        return resp

    def _output_config(self, schema: dict | None, effort: str) -> dict:
        cfg: dict = {"effort": effort}
        if schema is not None and self._use_format:
            cfg["format"] = {"type": "json_schema", "schema": schema}
        return cfg

    def json_call(self, system, user, schema, *, effort="low", max_tokens=6000) -> str:
        resp = self._create(
            max_tokens=max_tokens,
            # The system prompt is identical for every item in a run: cache it.
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
            output_config=self._output_config(schema, effort),
        )
        return "".join(b.text for b in resp.content if b.type == "text")

    async def tool_loop(self, system, user, tools, execute, schema, *, max_steps=6):
        api_tools = [{"name": t.name, "description": t.description, "input_schema": t.input_schema} for t in tools]
        messages: list[dict] = [{"role": "user", "content": user}]
        trace: list[dict] = []
        for _ in range(max_steps):
            resp = await asyncio.to_thread(
                self._create, max_tokens=16000, system=system, messages=messages, tools=api_tools,
                output_config=self._output_config(schema, "medium"))
            # Send the full content back (thinking blocks included) on the next turn.
            messages.append({"role": "assistant", "content": [b.model_dump(exclude_none=True) for b in resp.content]})
            if resp.stop_reason != "tool_use":
                return "".join(b.text for b in resp.content if b.type == "text"), trace
            results = []
            for b in resp.content:
                if b.type != "tool_use":
                    continue
                out = await execute(b.name, dict(b.input))
                trace.append({"tool": b.name, "input": dict(b.input), "ok": out.get("ok", True)})
                results.append({"type": "tool_result", "tool_use_id": b.id,
                                "content": json.dumps(out)[:12000], "is_error": out.get("ok") is False})
            messages.append({"role": "user", "content": results})
        raise LLMError(f"tool loop did not finish within {max_steps} steps")


class OpenAICompatLLM(LLM):
    def __init__(self, settings: Settings):
        super().__init__(settings)
        import openai

        self._openai = openai
        if not settings.llm_api_key and "localhost" not in settings.llm_base_url:
            raise LLMFatalError("LLM_PROVIDER=openai needs LLM_API_KEY (and LLM_BASE_URL for non-OpenAI hosts).")
        self.client = openai.OpenAI(api_key=settings.llm_api_key or "none",
                                    base_url=settings.llm_base_url or None, max_retries=4, timeout=120)

    def _chat(self, **kw):
        o = self._openai
        try:
            resp = self.client.chat.completions.create(model=self.s.model, temperature=0.2, **kw)
        except o.AuthenticationError as e:
            raise LLMFatalError("Provider rejected LLM_API_KEY.") from e
        except o.NotFoundError as e:
            raise LLMFatalError(f"Model {self.s.model!r} not found at {self.s.llm_base_url}.") from e
        except o.RateLimitError as e:
            raise LLMError("rate limited after retries") from e
        except (o.APIStatusError, o.APIConnectionError) as e:
            raise LLMError(f"API error: {e}") from e
        if resp.usage:
            self.usage.add(resp.usage.prompt_tokens, resp.usage.completion_tokens)
        return resp

    @staticmethod
    def _schema_hint(schema: dict) -> str:
        return ("\n\nReply with a single JSON object (no prose, no code fences) that validates against "
                f"this JSON schema:\n{json.dumps(schema)}")

    def json_call(self, system, user, schema, *, effort="low", max_tokens=2000) -> str:
        resp = self._chat(
            max_tokens=max_tokens, response_format={"type": "json_object"},
            messages=[{"role": "system", "content": system + self._schema_hint(schema)},
                      {"role": "user", "content": user}])
        return resp.choices[0].message.content or ""

    async def tool_loop(self, system, user, tools, execute, schema, *, max_steps=6):
        api_tools = [{"type": "function", "function": {"name": t.name, "description": t.description,
                                                         "parameters": t.input_schema}} for t in tools]
        messages: list[dict] = [{"role": "system", "content": system + self._schema_hint(schema)},
                                {"role": "user", "content": user}]
        trace: list[dict] = []
        for _ in range(max_steps):
            resp = await asyncio.to_thread(self._chat, max_tokens=3000, messages=messages, tools=api_tools)
            msg = resp.choices[0].message
            messages.append(msg.model_dump(exclude_none=True))
            if not msg.tool_calls:
                return msg.content or "", trace
            for call in msg.tool_calls:
                try:
                    args = json.loads(call.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                out = await execute(call.function.name, args)
                trace.append({"tool": call.function.name, "input": args, "ok": out.get("ok", True)})
                messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(out)[:12000]})
        raise LLMError(f"tool loop did not finish within {max_steps} steps")


class CodexLLM(LLM):
    """OpenAI Codex, driven programmatically through `codex exec` (uses your Codex / ChatGPT login).

    Each call is one ephemeral, read-only Codex session in an empty temp dir, with
    `--output-schema` enforcing the JSON shape. For the analyst step Codex is given
    the edwatch MCP server via `-c mcp_servers.edwatch...`, so Codex itself
    discovers and calls the MCP tools; we read the calls back from the JSONL events.
    """

    NO_TOOLS = ("Answer only from the text in this prompt. Do not run shell commands, "
                "read files or browse.\n\n")

    def __init__(self, settings: Settings):
        super().__init__(settings)
        import shutil

        self.exe = shutil.which("codex")
        if not self.exe:
            raise LLMFatalError("LLM_PROVIDER=codex needs the Codex CLI on PATH (npm i -g @openai/codex; codex login).")

    def _run(self, prompt: str, schema: dict, effort: str, extra: list[str] | None = None,
             timeout: int = 420) -> tuple[str, list[dict]]:
        import os
        import subprocess
        import tempfile

        with tempfile.TemporaryDirectory(prefix="edwatch-codex-") as tmp:
            schema_path = os.path.join(tmp, "schema.json")
            out_path = os.path.join(tmp, "out.txt")
            with open(schema_path, "w", encoding="utf-8") as f:
                json.dump(schema, f)
            cmd = [self.exe, "exec", "--ephemeral", "--skip-git-repo-check", "-s", "read-only",
                   "--json", "--output-schema", schema_path, "-o", out_path, "-C", tmp,
                   "-c", f'model_reasoning_effort="{effort}"']
            if self.s.llm_model:
                cmd += ["-m", self.s.llm_model]
            cmd += (extra or []) + ["-"]
            try:
                proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True,
                                      encoding="utf-8", errors="replace", timeout=timeout)
            except subprocess.TimeoutExpired as e:
                raise LLMError(f"codex timed out after {timeout}s") from e
            events = []
            for line in proc.stdout.splitlines():
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
            for ev in events:
                if ev.get("type") == "turn.completed":
                    u = ev.get("usage", {})
                    cached = u.get("cached_input_tokens", 0)
                    self.usage.add(u.get("input_tokens", 0) - cached, u.get("output_tokens", 0), cached)
            if proc.returncode != 0:
                err = (proc.stderr or "").strip().splitlines()[-1:] or ["unknown error"]
                if "login" in err[0].lower() or "unauthorized" in err[0].lower():
                    raise LLMFatalError(f"codex is not logged in: run `codex login` ({err[0]})")
                raise LLMError(f"codex exited {proc.returncode}: {err[0][:300]}")
            try:
                with open(out_path, encoding="utf-8") as f:
                    return f.read(), events
            except FileNotFoundError as e:
                raise LLMError("codex produced no final message") from e

    def json_call(self, system, user, schema, *, effort="low", max_tokens=6000) -> str:
        text, _ = self._run(f"{self.NO_TOOLS}{system}\n\n---\n\n{user}", schema, effort)
        return text

    async def tool_loop(self, system, user, tools, execute, schema, *, max_steps=6):
        import sys

        from edwatch.config import ROOT

        py = sys.executable.replace("\\", "/")
        src = str(ROOT / "src").replace("\\", "/")
        names = json.dumps([t.name for t in tools])
        extra = [
            "-c", f'mcp_servers.edwatch.command="{py}"',
            "-c", 'mcp_servers.edwatch.args=["-m","edwatch.mcp_server"]',
            "-c", f'mcp_servers.edwatch.env={{PYTHONPATH="{src}",PYTHONIOENCODING="utf-8"}}',
            "-c", f"mcp_servers.edwatch.enabled_tools={names}",
            "-c", "mcp_servers.edwatch.startup_timeout_sec=30",
            # `codex exec` runs with approval policy "never", which rejects every MCP call
            # that needs approval. Pre-approve only this server (and only the tools in
            # enabled_tools above); everything else stays read-only and sandboxed.
            "-c", 'mcp_servers.edwatch.default_tools_approval_mode="approve"',
        ]
        prompt = (f"{system}\n\nYou have the `edwatch` MCP server. Use only its tools "
                  f"({', '.join(t.name for t in tools)}); do not run shell commands.\n\n---\n\n{user}")
        text, events = await asyncio.to_thread(self._run, prompt, schema, "medium", extra, 600)
        trace = []
        for ev in events:
            item = ev.get("item") or {}
            if ev.get("type") == "item.completed" and item.get("type") == "mcp_tool_call":
                trace.append({"tool": item.get("tool"), "input": item.get("arguments"),
                              "ok": item.get("status") == "completed" and not item.get("error")})
        return text, trace


def make_llm(settings: Settings) -> LLM:
    if settings.llm_provider == "anthropic":
        return AnthropicLLM(settings)
    if settings.llm_provider == "openai":
        return OpenAICompatLLM(settings)
    if settings.llm_provider == "codex":
        return CodexLLM(settings)
    raise LLMFatalError(f"Unknown LLM_PROVIDER {settings.llm_provider!r} (use 'anthropic', 'openai' or 'codex').")
