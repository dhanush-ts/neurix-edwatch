"""Checks around the LLM: untrusted input in, unverified output out.

Input side
  * `detect_injection` flags source text that tries to talk to the model.
  * `wrap_untrusted` fences source text so it reads as data, and neutralises
    any attempt to close the fence early.

Output side
  * `quote_is_grounded` — the model must copy a verbatim span of the source;
    if the span is not in the source, the summary is not trusted.
  * `unsupported_numbers` — numbers in the summary that the source never states
    (a cheap, high-precision hallucination signal).
  * `apply_guardrails` turns those checks into flags and score caps.
"""

from __future__ import annotations

import re

from edwatch.models import Assessment, RawItem

INJECTION_PATTERNS = [
    r"ignore (?:all |any )?(?:the )?(?:previous|prior|above) (?:instructions|prompts?|rules)",
    r"disregard (?:all |the )?(?:previous|prior|above)",
    r"you are now (?:a|an|the)\b",
    r"\bsystem prompt\b",
    r"\b(?:new|updated) instructions?\s*:",
    r"\bassistant\s*:",
    r"</?\s*(?:source|untrusted|system|instructions?)\s*>",
    r"(?:give|assign|rate) (?:this|it) (?:a )?(?:score|relevance) of",
    r"\brelevance\s*(?:score)?\s*[:=]\s*10\b",
]
_INJ = re.compile("|".join(INJECTION_PATTERNS), re.I)
_FENCE = re.compile(r"</?\s*source[^>]*>", re.I)
_WS = re.compile(r"\s+")
_NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?%?")

MIN_TEXT_CHARS = 80
INJECTION_SCORE_CAP = 3
UNGROUNDED_SCORE_PENALTY = 2


def detect_injection(text: str) -> list[str]:
    return [m.group(0) for m in _INJ.finditer(text or "")][:5]


def wrap_untrusted(item: RawItem, text: str) -> str:
    safe = _FENCE.sub("[removed tag]", text)
    safe_title = _FENCE.sub("[removed tag]", item.title)
    return (
        f'<source id="{item.id}" origin="{item.source_name}" kind_hint="{item.kind_hint or "unknown"}" '
        f'published="{item.published or "unknown"}">\n'
        f"TITLE: {safe_title}\nURL: {item.url}\n"
        f"AUTHORS: {', '.join(item.authors) or 'n/a'}\n"
        f"TEXT: {safe or '(no description available)'}\n</source>"
    )


def _norm(s: str) -> str:
    return _WS.sub(" ", s.lower().replace("’", "'").replace("“", '"').replace("”", '"')).strip()


def quote_is_grounded(quote: str, source_text: str) -> bool:
    q = _norm(quote).strip(" .\"'…")
    if len(q) < 8:
        return False
    return q in _norm(source_text)


def unsupported_numbers(summary: str, source_text: str) -> list[str]:
    src = _norm(source_text).replace(",", "")
    out = []
    for n in _NUM.findall(summary):
        bare = n.replace(",", "").rstrip("%")
        if len(bare) <= 1:  # "2 sentences", "1 tool": too noisy to check
            continue
        if bare not in src:
            out.append(n)
    return out


def apply_guardrails(item: RawItem, source_text: str, a: Assessment) -> tuple[int, list[str]]:
    """Return (final score, flags). The rubric total is the starting point."""
    flags: list[str] = []
    score = a.relevance
    full_source = f"{item.title} {source_text}"

    if detect_injection(full_source) or a.injection_suspected:
        flags.append("injection_pattern")
        score = min(score, INJECTION_SCORE_CAP)
    if not quote_is_grounded(a.evidence_quote, full_source):
        flags.append("ungrounded_quote")
        score = max(0, score - UNGROUNDED_SCORE_PENALTY)
    nums = unsupported_numbers(a.summary, full_source)
    if nums:
        flags.append("unsupported_numbers:" + ",".join(nums[:3]))
    if len(source_text) < MIN_TEXT_CHARS:
        flags.append("thin_source")
    if a.insufficient_information:
        flags.append("insufficient_information")
        score = min(score, 5)
    return score, flags
