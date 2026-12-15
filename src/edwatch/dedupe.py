"""Duplicate detection: canonical URLs, normalised titles and near-duplicate titles.

Three layers, cheapest first:
1. canonical URL  -> same page reached through tracking params, http/https, www, arXiv versions
2. title key      -> same story syndicated under different URLs (Google News, HN reposts)
3. title Jaccard  -> near-identical titles ("X launches Y" vs "X launches Y for schools")
"""

from __future__ import annotations

import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_TRACKING = re.compile(r"^(utm_|fbclid|gclid|mc_|ref$|ref_src|source$|oc$|ved$|usg$)")
_ARXIV = re.compile(r"arxiv\.org/(?:abs|pdf|html)/([0-9]{4}\.[0-9]{4,5}|[a-z\-]+/[0-9]{7})(?:v\d+)?", re.I)
_WORD = re.compile(r"[a-z0-9]+")
_STOP = {"a", "an", "the", "of", "for", "to", "in", "on", "and", "with", "is", "are", "how", "new", "by", "at"}


def canonical_url(url: str) -> str:
    url = (url or "").strip()
    m = _ARXIV.search(url)
    if m:
        return f"arxiv:{m.group(1).lower()}"
    try:
        parts = urlsplit(url)
    except ValueError:
        return url.lower()
    host = parts.netloc.lower().removeprefix("www.").removeprefix("m.")
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=False) if not _TRACKING.match(k.lower())]
    path = parts.path.rstrip("/") or "/"
    return urlunsplit(("https", host, path, urlencode(sorted(query)), ""))


def strip_publisher_suffix(title: str) -> str:
    """Google News appends ' - Publisher'. Drop it so syndicated copies match."""
    if " - " in title:
        head, _, tail = title.rpartition(" - ")
        if len(tail) <= 40 and len(head) >= 20:
            return head
    return title


def title_key(title: str) -> str:
    return " ".join(_WORD.findall(strip_publisher_suffix(title).lower()))


def _tokens(title: str) -> set[str]:
    return {w for w in _WORD.findall(strip_publisher_suffix(title).lower()) if w not in _STOP and len(w) > 1}


def title_similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def is_near_duplicate(title: str, others: list[str], threshold: float = 0.8) -> bool:
    return any(title_similarity(title, o) >= threshold for o in others)
