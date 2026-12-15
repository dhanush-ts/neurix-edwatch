"""Command line: `edwatch run | schedule | ui | mcp | feedback | history`."""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler

from edwatch.config import get_settings
from edwatch.llm import LLMFatalError


def setup_logging(settings, verbose: bool) -> None:
    (settings.data_dir / "logs").mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    err = logging.StreamHandler(sys.stderr)
    err.setFormatter(fmt)
    fileh = RotatingFileHandler(settings.data_dir / "logs" / "edwatch.log", maxBytes=2_000_000,
                                backupCount=3, encoding="utf-8")
    fileh.setFormatter(fmt)
    root.handlers = [err, fileh]
    for noisy in ("httpx", "httpcore", "mcp", "anthropic", "openai"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def cmd_run(args, settings) -> int:
    from edwatch.pipeline import run_sync

    try:
        res = run_sync(settings, dry_run=args.dry_run)
    except LLMFatalError as e:
        logging.error("%s", e)
        return 2
    st = res.stats
    print(f"\nRun #{res.run_id}: fetched {st.get('fetched')} | new {st.get('new')} | "
          f"duplicates {st.get('duplicates')} | already seen {st.get('already_seen')} | "
          f"pre-filtered out {st.get('prefiltered_out')} | deferred {st.get('deferred')}")
    failed = [s for s in st.get("sources", []) if not s["ok"]]
    for s in failed:
        print(f"  source failed: {s['name']}: {s['error']}")
    if args.dry_run:
        print(f"\nDry run: {len(st['would_score'])} items would be sent to the LLM:")
        for i in st["would_score"]:
            print(f"  - [{i['source']}] {i['title'][:100]}")
        return 0
    print(f"Scored {st.get('scored')} (failed {st.get('llm_failed')}, repaired {st.get('repaired')}); "
          f"{len(res.digest.items) if res.digest else 0} in digest; est. cost ${st.get('cost_usd', 0):.3f}")
    for p in res.paths:
        print(f"  wrote {p}")
    return 0


def cmd_schedule(args, settings) -> int:
    """A minimal in-process scheduler for machines without cron / GitHub Actions."""
    every = timedelta(hours=args.every or settings.schedule_every_hours)
    logging.info("scheduler: running now, then every %s (Ctrl+C to stop)", every)
    while True:
        started = datetime.now()
        try:
            cmd_run(argparse.Namespace(dry_run=False), settings)
        except Exception:  # keep the scheduler alive; the next run retries
            logging.exception("run failed")
        nxt = started + every
        logging.info("next run at %s", nxt.strftime("%Y-%m-%d %H:%M"))
        time.sleep(max(60.0, (nxt - datetime.now()).total_seconds()))


def cmd_feedback(args, settings) -> int:
    from edwatch.store import Store

    store = Store(settings.db_path)
    if not store.get_scored(args.item_id):
        print(f"No scored item with id {args.item_id}")
        return 1
    store.set_feedback(args.item_id, args.verdict == "useful", args.note or "")
    print(f"Recorded: {args.item_id} -> {args.verdict}")
    return 0


def cmd_history(args, settings) -> int:
    from edwatch.store import Store

    for r in Store(settings.db_path).runs(args.limit):
        st = r["stats"]
        print(f"#{r['id']} {r['started']}  fetched={st.get('fetched')} new={st.get('new')} "
              f"scored={st.get('scored')} cost=${st.get('cost_usd', 0)}  {r['digest_path'] or ''}")
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="edwatch", description="AI & education watch for NeuriX Learn")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run the watch once")
    r.add_argument("--dry-run", action="store_true", help="fetch + dedupe + pre-filter only; no LLM, nothing marked seen")
    s = sub.add_parser("schedule", help="run now and then every N hours")
    s.add_argument("--every", type=float, help="hours between runs (default SCHEDULE_EVERY_HOURS)")
    u = sub.add_parser("ui", help="browse digests and give feedback in the browser")
    u.add_argument("--port", type=int, default=8000)
    sub.add_parser("mcp", help="serve the edwatch MCP server on stdio")
    f = sub.add_parser("feedback", help="mark an item useful / not useful")
    f.add_argument("item_id")
    f.add_argument("verdict", choices=["useful", "not-useful"])
    f.add_argument("--note")
    h = sub.add_parser("history", help="list past runs")
    h.add_argument("--limit", type=int, default=20)

    args = p.parse_args(argv)
    settings = get_settings()

    if args.cmd == "mcp":
        from edwatch.mcp_server import main as serve

        serve()
        return 0
    setup_logging(settings, args.verbose)
    if args.cmd == "ui":
        from edwatch.web import create_app

        print(f"Open http://127.0.0.1:{args.port}")
        create_app(settings).run(host="127.0.0.1", port=args.port)
        return 0
    return {"run": cmd_run, "schedule": cmd_schedule, "feedback": cmd_feedback,
            "history": cmd_history}[args.cmd](args, settings)


if __name__ == "__main__":
    sys.exit(main())
