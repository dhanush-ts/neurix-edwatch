"""One run of the watch: collect -> clean & dedupe -> pre-filter -> enrich -> score -> select
-> group -> analyst -> render & deliver.

All source access goes through the MCP server (ToolBox). The LLM is only used
for scoring and the analyst step.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Callable

from pydantic import ValidationError

from edwatch.analyst import run_analyst
from edwatch.config import Settings
from edwatch.dedupe import canonical_url, is_near_duplicate, title_key
from edwatch.deliver import post_webhooks, write_files
from edwatch.digest import DigestData
from edwatch.grouping import group_items
from edwatch.guardrails import MIN_TEXT_CHARS
from edwatch.llm import LLM, make_llm
from edwatch.mcp_client import ToolBox
from edwatch.models import RawItem, ScoredItem
from edwatch.prefilter import rank_for_scoring
from edwatch.scoring import build_system_prompt, score_item
from edwatch.store import Store

log = logging.getLogger(__name__)

SOURCE_PRIORITY = {"arxiv": 0, "federal_register": 1, "github": 2, "rss": 3, "hackernews": 4}
MAX_ENRICH = 12
# News and policy feeds (RSS, Federal Register) usually give a one- or two-sentence
# teaser. That was too little for the LLM to judge a policy story (run #1 scored them
# 3-4 with insufficient_information), so these get the full article below this length.
NEWS_SOURCES = {"rss", "federal_register"}
NEWS_ENRICH_CHARS = 600


@dataclass
class RunResult:
    run_id: int
    stats: dict
    digest: DigestData | None = None
    paths: list[str] = field(default_factory=list)


# --- collection -----------------------------------------------------------------

def plan_source_calls(cfg: dict, days: int) -> list[tuple[str, str, dict]]:
    """(label, tool name, arguments) for every configured source query."""
    calls: list[tuple[str, str, dict]] = []
    a = cfg.get("arxiv", {})
    if a.get("enabled", True):
        for q in a.get("queries", []):
            calls.append((f"arXiv: {q[:40]}", "search_arxiv", {"query": q, "max_results": a.get("max_results", 40), "days": days}))
    h = cfg.get("hackernews", {})
    if h.get("enabled", True):
        for q in h.get("queries", []):
            calls.append((f"Hacker News: {q}", "search_hackernews", {"query": q, "days": days, "hits": h.get("hits_per_query", 15)}))
    g = cfg.get("github", {})
    if g.get("enabled", True):
        for q in g.get("queries", []):
            calls.append((f"GitHub: {q}", "search_github", {"query": q, "days": days, "per_query": g.get("per_query", 8)}))
    for feed in cfg.get("rss", []):
        calls.append((f"RSS: {feed['name']}", "fetch_rss",
                      {"url": feed["url"], "name": feed["name"], "days": days, "kind_hint": feed.get("kind_hint")}))
    f = cfg.get("federal_register", {})
    if f.get("enabled", True):
        for t in f.get("terms", []):
            calls.append((f"Federal Register: {t}", "search_federal_register", {"term": t, "days": days, "per_page": f.get("per_page", 15)}))
    return calls


async def collect(tb: ToolBox, cfg: dict, days: int) -> tuple[list[RawItem], list[dict], int]:
    calls = plan_source_calls(cfg, days)
    sem = asyncio.Semaphore(6)  # be polite to the upstream APIs

    async def one(label, tool, args):
        async with sem:
            return label, await tb.call(tool, args)

    results = await asyncio.gather(*(one(*c) for c in calls))
    items: list[RawItem] = []
    health: list[dict] = []
    invalid = 0
    for label, res in results:
        good = 0
        for raw in res.get("items", []):
            try:
                it = RawItem.model_validate(raw)
            except ValidationError:
                invalid += 1
                continue
            if not it.title.strip() or not it.url.startswith(("http://", "https://")):
                invalid += 1  # unreliable / missing data: no title or no usable link
                continue
            items.append(it)
            good += 1
        health.append({"name": label, "ok": bool(res.get("ok", True)), "count": good, "error": res.get("error") or ""})
    return items, health, invalid


# --- dedupe -------------------------------------------------------------------------

def dedupe_batch(items: list[RawItem]) -> tuple[list[RawItem], int]:
    """Drop duplicates inside one run. Prefer the most authoritative / richest copy."""
    items = sorted(items, key=lambda i: (SOURCE_PRIORITY.get(i.source, 9), -len(i.text)))
    kept: list[RawItem] = []
    seen_ids, seen_keys, titles = set(), set(), []
    for it in items:
        k = title_key(it.title)
        if it.id in seen_ids or k in seen_keys or is_near_duplicate(it.title, titles):
            continue
        seen_ids.add(it.id)
        seen_keys.add(k)
        titles.append(it.title)
        kept.append(it)
    return kept, len(items) - len(kept)


def drop_seen(items: list[RawItem], store: Store) -> tuple[list[RawItem], int]:
    ids = store.seen_ids([i.id for i in items])
    keys = store.seen_title_keys([title_key(i.title) for i in items])
    recent = store.recent_titles()
    fresh = [i for i in items if i.id not in ids and title_key(i.title) not in keys
             and not is_near_duplicate(i.title, recent, threshold=0.85)]
    return fresh, len(items) - len(fresh)


# --- enrichment -----------------------------------------------------------------------

async def enrich_thin(tb: ToolBox, items: list[RawItem]) -> int:
    """Items whose feed gave (almost) no text get the page text, via the MCP fetch tool."""
    def needs(i: RawItem) -> bool:
        limit = NEWS_ENRICH_CHARS if i.source in NEWS_SOURCES else MIN_TEXT_CHARS
        return len(i.text) < limit and "news.google.com" not in i.url  # Google News links are JS redirects

    # thinnest first, so the budget goes where it helps most
    thin = sorted((i for i in items if needs(i)), key=lambda i: len(i.text))[:MAX_ENRICH]

    async def one(it: RawItem) -> bool:
        res = await tb.call("fetch_page_text", {"url": it.url, "max_chars": 2500})
        page = res.get("text", "") if res.get("ok") else ""
        if len(page) > len(it.text):
            # keep the feed's own text first: it is the publisher's summary of the story
            it.text = f"{it.text}\n\n{page}".strip() if it.text and it.text not in page else page
            return True
        return False

    return sum(await asyncio.gather(*(one(i) for i in thin)))


# --- scoring ---------------------------------------------------------------------------

async def score_all(llm: LLM, system: str, items: list[RawItem], concurrency: int):
    sem = asyncio.Semaphore(concurrency)

    async def one(it: RawItem):
        async with sem:
            return it, await asyncio.to_thread(score_item, llm, system, it)

    return await asyncio.gather(*(one(i) for i in items))


# --- the run ----------------------------------------------------------------------------

async def run_once(settings: Settings, *, llm: LLM | None = None, dry_run: bool = False,
                   toolbox_factory: Callable[[], ToolBox] = ToolBox) -> RunResult:
    store = Store(settings.db_path)
    run_id = store.start_run()
    cfg = settings.sources()
    stats: dict = {"model": settings.model if not dry_run else "(dry run)"}
    if not dry_run and llm is None:
        llm = make_llm(settings)  # fails fast on bad provider config, before any fetching

    async with toolbox_factory() as tb:
        raw, health, invalid = await collect(tb, cfg, settings.lookback_days)
        stats.update(fetched=len(raw), invalid=invalid, sources=health,
                     sources_ok=sum(1 for h in health if h["ok"]))
        log.info("fetched %d items from %d/%d source queries", len(raw), stats["sources_ok"], len(health))

        batch, dup = dedupe_batch(raw)
        fresh, already = drop_seen(batch, store)
        to_score, rejected, deferred = rank_for_scoring(fresh, settings.max_items_to_score)
        stats.update(duplicates=dup, already_seen=already, new=len(fresh),
                     prefiltered_out=len(rejected), deferred=len(deferred))

        if dry_run:
            stats["would_score"] = [{"title": i.title, "source": i.source_name, "url": i.url} for i in to_score]
            store.finish_run(run_id, stats, None)
            return RunResult(run_id, stats)

        for it in rejected:
            store.mark_seen(it, "filtered", run_id, canonical_url(it.url), title_key(it.title))
        stats["enriched"] = await enrich_thin(tb, to_score)

        system = build_system_prompt(settings.product_context(), store.feedback_examples())
        results = await score_all(llm, system, to_score, settings.llm_concurrency)

        scored: list[ScoredItem] = []
        failures = []
        for it, res in results:
            if res.scored is None:
                failures.append({"title": it.title, "error": res.error})
                continue  # not marked seen: retried next run
            scored.append(res.scored)
            store.mark_seen(it, "scored", run_id, canonical_url(it.url), title_key(it.title))
        if to_score and not scored and failures:
            # Every call failed: most likely an outage or quota problem, not bad items.
            log.error("all %d LLM calls failed; first error: %s", len(failures), failures[0]["error"])
        stats.update(scored=len(scored), llm_failed=len(failures), failures=failures[:10],
                     repaired=sum(1 for _, r in results if r.repaired))

        scored.sort(key=lambda s: s.score, reverse=True)
        selected = [s for s in scored if s.score >= settings.min_score_in_digest][: settings.max_items_in_digest]
        stats["below_threshold"] = len(scored) - len(selected)
        groups = group_items(selected)
        selected_ids = {s.id for s in selected}
        for s in scored:
            store.save_assessment(s, run_id, in_digest=s.id in selected_ids)

        report, trace, err = None, [], None
        if settings.analyst_enabled and selected:
            report, trace, err = await run_analyst(llm, tb, selected, settings.product_context())
        stats.update(analyst_tools=trace, analyst_error=err)

    stats["usage"] = llm.usage.as_dict()
    stats["cost_usd"] = round(llm.usage.cost_usd(*settings.prices()), 4)
    digest = DigestData(run_id=run_id, items=selected, groups=groups, report=report, stats=stats)
    md, page = write_files(digest, settings)
    stats["delivery_errors"] = post_webhooks(digest, settings)
    store.finish_run(run_id, stats, str(md))
    return RunResult(run_id, stats, digest, [str(md), str(page)])


def run_sync(settings: Settings, **kw) -> RunResult:
    return asyncio.run(run_once(settings, **kw))
