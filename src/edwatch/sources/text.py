"""Turn HTML-ish feed content into short plain text."""

from __future__ import annotations

import html
import re
from datetime import datetime, timezone

_TAG = re.compile(r"<[^>]+>")
_SCRIPT = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.S | re.I)
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f​-‏ -‮⁦-⁩]")
_WS = re.compile(r"\s+")


def clean_text(raw: str | None, limit: int = 3000) -> str:
    if not raw:
        return ""
    t = _SCRIPT.sub(" ", raw)
    t = _TAG.sub(" ", t)
    t = html.unescape(t)
    t = _CTRL.sub("", t)  # also strips zero-width / bidi chars used to hide injected text
    t = _WS.sub(" ", t).strip()
    return t[:limit]


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def parse_iso(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
