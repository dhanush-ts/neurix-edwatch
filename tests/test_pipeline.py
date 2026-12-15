"""End-to-end run with fake MCP tools and a fake LLM: no network, no key."""

import asyncio
import json

from conftest import FakeLLM, FakeToolBox, make_item

from edwatch.analyst import run_analyst
from edwatch.pipeline import run_once
from edwatch.store import Store


def _sources():
    return {
        "search_arxiv": [make_item()],
        "search_hackernews": [
            make_item(title="Show HN: An AI math tutor that gives Socratic hints to students",
                      url="https://example.com/tutor?utm_source=hn", source="hackernews",
                      text="An open-source AI tutor for middle school math that asks guiding questions instead of giving answers."),
            make_item(title="Rust 2.0 released", url="https://blog.rust-lang.org/2", source="hackernews",
                      text="The Rust team announces a new release with faster compile times."),  # off-topic
        ],
        "fetch_rss": [make_item(source="rss", url="https://news.example.com/kt")],  # duplicate title of arXiv item
    }


def run(settings, llm, tb):
    return asyncio.run(run_once(settings, llm=llm, toolbox_factory=lambda: tb))


def test_full_run_writes_digest_and_skips_seen_items_next_time(settings):
    res = run(settings, FakeLLM(), FakeToolBox(_sources()))
    st = res.stats
    assert st["fetched"] == 4 and st["duplicates"] == 1 and st["prefiltered_out"] == 1 and st["scored"] == 2
    md = open(res.paths[0], encoding="utf-8").read()
    assert "Summary (from source)" in md and "Roadmap idea (recommendation" in md
    assert "This week's top picks" in md and "## Run report" in md

    res2 = run(settings, FakeLLM(), FakeToolBox(_sources()))
    assert res2.stats["new"] == 0 and res2.stats["already_seen"] == 3 and res2.stats["scored"] == 0


def test_source_failure_is_reported_and_run_continues(settings):
    res = run(settings, FakeLLM(), FakeToolBox(_sources(), fail_tools={"fetch_rss"}))
    failed = [s for s in res.stats["sources"] if not s["ok"]]
    assert len(failed) == 1 and "503" in failed[0]["error"]
    assert res.stats["scored"] == 2
    assert "failed: HTTP 503" in open(res.paths[0], encoding="utf-8").read()


def test_items_whose_scoring_failed_are_retried_next_run(settings):
    llm = FakeLLM(["garbage"] * 4)  # both items fail twice
    res = run(settings, llm, FakeToolBox(_sources()))
    assert res.stats["llm_failed"] == 2 and res.stats["scored"] == 0
    res2 = run(settings, FakeLLM(), FakeToolBox(_sources()))
    assert res2.stats["scored"] == 2  # not marked seen, so picked up again


def test_missing_title_or_bad_url_is_dropped(settings):
    bad = {"search_arxiv": [make_item(title=" "), make_item(url="ftp://x.org/a")]}
    res = run(settings, FakeLLM(), FakeToolBox(bad))
    assert res.stats["invalid"] == 2 and res.stats["fetched"] == 0


def test_feedback_is_used_in_next_run_prompt(settings):
    res = run(settings, FakeLLM(), FakeToolBox(_sources()))
    store = Store(settings.db_path)
    item_id = res.digest.items[0].id
    store.set_feedback(item_id, False, "we already do this")
    examples = store.feedback_examples()
    assert examples and examples[0]["note"] == "we already do this"


def test_analyst_hallucinated_ids_are_dropped(settings):
    res = run(settings, FakeLLM(), FakeToolBox(_sources()))
    reply = json.dumps({"headline": "Two things this week.", "top_picks": [
        {"item_id": "deadbeefdeadbeef", "recommendation": "Something about an item that does not exist."}],
        "trend_note": ""})
    report, trace, err = asyncio.run(run_analyst(FakeLLM(analyst_reply=reply), FakeToolBox(), res.digest.items, "ctx"))
    assert report is None and "no valid item ids" in err
    assert trace and trace[0]["tool"] == "search_past_items"
