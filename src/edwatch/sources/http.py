"""One HTTP helper for every source: timeouts, retries with backoff, Retry-After."""

from __future__ import annotations

import logging
import random
import time

import httpx

log = logging.getLogger(__name__)

USER_AGENT = "edwatch/0.1 (AI-in-education digest; +https://github.com/)"
RETRY_STATUS = {429, 500, 502, 503, 504}


class SourceError(RuntimeError):
    """A source could not be fetched. The pipeline records it and carries on."""


def get(url: str, *, params: dict | None = None, headers: dict | None = None,
        timeout: float = 25.0, retries: int = 3) -> httpx.Response:
    hdrs = {"User-Agent": USER_AGENT, **(headers or {})}
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            r = httpx.get(url, params=params, headers=hdrs, timeout=timeout, follow_redirects=True)
            if r.status_code in RETRY_STATUS and attempt < retries:
                wait = _retry_after(r) or (2 ** attempt + random.random())
                log.warning("HTTP %s from %s, retrying in %.1fs", r.status_code, _host(url), wait)
                time.sleep(min(wait, 30))
                continue
            if r.status_code == 403 and "github.com" in url and r.headers.get("x-ratelimit-remaining") == "0":
                raise SourceError("GitHub rate limit reached (set GITHUB_TOKEN to raise it)")
            r.raise_for_status()
            return r
        except httpx.HTTPStatusError as e:
            raise SourceError(f"HTTP {e.response.status_code} from {_host(url)}") from e
        except httpx.HTTPError as e:  # timeouts, DNS, connection resets
            last = e
            if attempt < retries:
                time.sleep(2 ** attempt + random.random())
                continue
    raise SourceError(f"{type(last).__name__} fetching {_host(url)}: {last}")


def _retry_after(r: httpx.Response) -> float | None:
    v = r.headers.get("retry-after")
    try:
        return float(v) if v else None
    except ValueError:
        return None


def _host(url: str) -> str:
    return httpx.URL(url).host
