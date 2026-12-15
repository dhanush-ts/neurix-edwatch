"""Delivery: files always; Slack / Discord when a webhook is configured."""

from __future__ import annotations

import logging
from pathlib import Path

import httpx

from edwatch.config import Settings
from edwatch.digest import DigestData, render_html, render_markdown

log = logging.getLogger(__name__)


def write_files(d: DigestData, settings: Settings) -> tuple[Path, Path]:
    settings.digest_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{d.created:%Y-%m-%d}-run{d.run_id}"
    md = settings.digest_dir / f"{stem}.md"
    page = settings.digest_dir / f"{stem}.html"
    md.write_text(render_markdown(d), encoding="utf-8")
    page.write_text(render_html(d), encoding="utf-8")
    (settings.digest_dir / "latest.md").write_text(render_markdown(d), encoding="utf-8")
    return md, page


def _short_text(d: DigestData, limit: int) -> str:
    lines = [f"*NeuriX AI & Education Watch* — {d.created:%Y-%m-%d} ({len(d.items)} items)"]
    by_id = {s.id: s for s in d.items}
    picks = [by_id[p.item_id] for p in d.report.top_picks] if d.report else d.items[:3]
    if d.report:
        lines.append(d.report.headline)
    for s in picks:
        lines.append(f"• {s.score}/10 {s.item.title} — {s.item.url}\n   ↳ {s.assessment.roadmap_idea.title}")
    text = "\n".join(lines)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def post_webhooks(d: DigestData, settings: Settings) -> list[str]:
    """Return a list of delivery errors (empty if all fine). Never raises."""
    errors = []
    targets = []
    if settings.slack_webhook_url:
        targets.append(("slack", settings.slack_webhook_url, {"text": _short_text(d, 3500)}))
    if settings.discord_webhook_url:
        targets.append(("discord", settings.discord_webhook_url, {"content": _short_text(d, 1900)}))
    for name, url, payload in targets:
        try:
            httpx.post(url, json=payload, timeout=15).raise_for_status()
        except httpx.HTTPError as e:
            log.warning("%s delivery failed: %s", name, e)
            errors.append(f"{name}: {e}")
    return errors
