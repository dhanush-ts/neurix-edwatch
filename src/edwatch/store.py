"""SQLite storage: seen items, assessments, runs and reader feedback.

SQLite because the whole state is a few MB per year, it needs no server, it
travels as one file (the GitHub Action caches it between runs), and both the
pipeline and the MCP server can read it.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from edwatch.models import RawItem, ScoredItem

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id            TEXT PRIMARY KEY,          -- sha1 of canonical URL
    canonical_url TEXT NOT NULL,
    title_key     TEXT NOT NULL,
    title         TEXT NOT NULL,
    url           TEXT NOT NULL,
    source        TEXT NOT NULL,
    source_name   TEXT NOT NULL,
    published     TEXT,
    raw_json      TEXT NOT NULL,
    status        TEXT NOT NULL,             -- scored | filtered | failed
    first_seen    TEXT NOT NULL,
    run_id        INTEGER
);
CREATE INDEX IF NOT EXISTS idx_items_title_key ON items(title_key);

CREATE TABLE IF NOT EXISTS assessments (
    item_id     TEXT PRIMARY KEY REFERENCES items(id),
    run_id      INTEGER NOT NULL,
    score       INTEGER NOT NULL,
    item_type   TEXT NOT NULL,
    theme       TEXT NOT NULL,
    flags       TEXT NOT NULL,
    json        TEXT NOT NULL,               -- full ScoredItem
    in_digest   INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    started     TEXT NOT NULL,
    finished    TEXT,
    stats_json  TEXT,
    digest_path TEXT
);

CREATE TABLE IF NOT EXISTS feedback (
    item_id   TEXT PRIMARY KEY REFERENCES items(id),
    useful    INTEGER NOT NULL,              -- 1 useful, 0 not useful
    note      TEXT,
    created   TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self._conn() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.path, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # --- runs ------------------------------------------------------------
    def start_run(self) -> int:
        with self._conn() as c:
            return c.execute("INSERT INTO runs(started) VALUES (?)", (now(),)).lastrowid

    def finish_run(self, run_id: int, stats: dict, digest_path: str | None) -> None:
        with self._conn() as c:
            c.execute("UPDATE runs SET finished=?, stats_json=?, digest_path=? WHERE id=?",
                      (now(), json.dumps(stats), digest_path, run_id))

    def runs(self, limit: int = 50) -> list[dict]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) | {"stats": json.loads(r["stats_json"] or "{}")} for r in rows]

    # --- seen items --------------------------------------------------------
    def seen_ids(self, ids: list[str]) -> set[str]:
        if not ids:
            return set()
        with self._conn() as c:
            q = f"SELECT id FROM items WHERE id IN ({','.join('?' * len(ids))})"
            return {r["id"] for r in c.execute(q, ids)}

    def seen_title_keys(self, keys: list[str]) -> set[str]:
        if not keys:
            return set()
        with self._conn() as c:
            q = f"SELECT title_key FROM items WHERE title_key IN ({','.join('?' * len(keys))})"
            return {r["title_key"] for r in c.execute(q, keys)}

    def recent_titles(self, limit: int = 2000) -> list[str]:
        with self._conn() as c:
            return [r["title"] for r in c.execute("SELECT title FROM items ORDER BY first_seen DESC LIMIT ?", (limit,))]

    def mark_seen(self, item: RawItem, status: str, run_id: int, canonical: str, tkey: str) -> None:
        with self._conn() as c:
            c.execute(
                """INSERT INTO items(id, canonical_url, title_key, title, url, source, source_name,
                                     published, raw_json, status, first_seen, run_id)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET status=excluded.status, run_id=excluded.run_id""",
                (item.id, canonical, tkey, item.title, item.url, item.source, item.source_name,
                 item.published, item.model_dump_json(), status, now(), run_id))

    # --- assessments -------------------------------------------------------
    def save_assessment(self, s: ScoredItem, run_id: int, in_digest: bool) -> None:
        with self._conn() as c:
            c.execute(
                """INSERT OR REPLACE INTO assessments(item_id, run_id, score, item_type, theme, flags, json, in_digest)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (s.id, run_id, s.score, s.assessment.item_type.value, s.assessment.theme,
                 json.dumps(s.flags), s.model_dump_json(), int(in_digest)))

    def scored_items(self, *, run_id: int | None = None, item_type: str | None = None,
                     min_score: int = 0, query: str | None = None, limit: int = 200,
                     digest_only: bool = False) -> list[dict]:
        sql = """SELECT a.*, f.useful, f.note, r.started AS run_started
                 FROM assessments a JOIN runs r ON r.id = a.run_id
                 LEFT JOIN feedback f ON f.item_id = a.item_id WHERE a.score >= ?"""
        args: list = [min_score]
        if run_id is not None:
            sql += " AND a.run_id = ?"
            args.append(run_id)
        if item_type:
            sql += " AND a.item_type = ?"
            args.append(item_type)
        if digest_only:
            sql += " AND a.in_digest = 1"
        if query:
            sql += " AND (a.json LIKE ? OR a.theme LIKE ?)"
            args += [f"%{query}%", f"%{query}%"]
        sql += " ORDER BY a.run_id DESC, a.score DESC LIMIT ?"
        args.append(limit)
        with self._conn() as c:
            rows = c.execute(sql, args).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["scored"] = ScoredItem.model_validate_json(r["json"])
            out.append(d)
        return out

    def get_scored(self, item_id: str) -> ScoredItem | None:
        with self._conn() as c:
            r = c.execute("SELECT json FROM assessments WHERE item_id=?", (item_id,)).fetchone()
        return ScoredItem.model_validate_json(r["json"]) if r else None

    # --- feedback ------------------------------------------------------------
    def set_feedback(self, item_id: str, useful: bool, note: str = "") -> None:
        with self._conn() as c:
            c.execute("INSERT OR REPLACE INTO feedback(item_id, useful, note, created) VALUES (?,?,?,?)",
                      (item_id, int(useful), note[:500], now()))

    def feedback_examples(self, limit: int = 8) -> list[dict]:
        """Recent judged items, balanced between useful and not useful, for few-shot calibration."""
        q = """SELECT f.useful, f.note, a.score, a.theme, a.item_type, i.title
               FROM feedback f JOIN assessments a ON a.item_id = f.item_id JOIN items i ON i.id = f.item_id
               WHERE f.useful = ? ORDER BY f.created DESC LIMIT ?"""
        half = max(1, limit // 2)
        with self._conn() as c:
            good = [dict(r) for r in c.execute(q, (1, half))]
            bad = [dict(r) for r in c.execute(q, (0, half))]
        return good + bad

    def feedback_summary(self) -> dict:
        with self._conn() as c:
            rows = c.execute(
                """SELECT a.theme, a.item_type, SUM(f.useful) AS useful, COUNT(*) AS total
                   FROM feedback f JOIN assessments a ON a.item_id = f.item_id
                   GROUP BY a.theme, a.item_type ORDER BY total DESC LIMIT 30""").fetchall()
        return {"by_theme": [dict(r) for r in rows]}
