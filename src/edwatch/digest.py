"""Render the digest as Markdown (the record) and HTML (for reading)."""

from __future__ import annotations

import html
from dataclasses import dataclass, field
from datetime import datetime, timezone

from edwatch.models import AnalystReport, ScoredItem

TYPE_BADGE = {"research": "📄 research", "tool": "🛠️ tool", "policy": "🏛️ policy"}
FLAG_TEXT = {
    "injection_pattern": "source text contains instructions aimed at an AI; score capped",
    "ungrounded_quote": "evidence quote not found verbatim in the source; treat summary with care",
    "thin_source": "source gave little text",
    "insufficient_information": "model said the source is too thin to judge",
}


@dataclass
class DigestData:
    run_id: int
    items: list[ScoredItem]
    groups: list[list[ScoredItem]]
    report: AnalystReport | None
    stats: dict
    created: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


def _flag_text(f: str) -> str:
    if f.startswith("unsupported_numbers:"):
        return f"numbers not found in source: {f.split(':', 1)[1]}"
    return FLAG_TEXT.get(f, f)


def _by_id(d: DigestData) -> dict[str, ScoredItem]:
    return {s.id: s for s in d.items}


def render_markdown(d: DigestData) -> str:
    st = d.stats
    out = [f"# NeuriX Learn · AI & Education Watch — {d.created:%Y-%m-%d}", ""]
    out.append(f"_Run #{d.run_id} · {st.get('fetched', 0)} items fetched from {st.get('sources_ok', 0)} sources · "
               f"{st.get('new', 0)} new · {st.get('scored', 0)} scored by the LLM · {len(d.items)} in this digest · "
               f"est. LLM cost ${st.get('cost_usd', 0):.3f}_")
    out.append("")
    out.append("> **How to read this.** *Summary* and *Evidence* restate the source (facts). "
               "*Why it matters* and *Roadmap idea* are the watch's recommendations (opinion). "
               "Relevance is 0–10: learner fit (0–3) + capability fit (0–3) + actionability (0–2) + evidence (0–2).")
    out.append("")

    if not d.items:
        out += ["No new items passed the relevance threshold this run.", ""]

    ids = _by_id(d)
    if d.report:
        out += ["## This week's top picks", "", f"**{d.report.headline}**", ""]
        for n, p in enumerate(d.report.top_picks, 1):
            s = ids[p.item_id]
            out.append(f"{n}. **[{s.item.title}]({s.item.url})** ({s.score}/10, {s.assessment.item_type.value})  ")
            out.append(f"   _Recommendation:_ {p.recommendation}")
        if d.report.trend_note:
            out += ["", f"_Trend:_ {d.report.trend_note}"]
        out.append("")

    multi = [g for g in d.groups if len(g) > 1]
    if multi:
        out += ["## Related items", ""]
        for g in multi:
            out.append(f"- **{g[0].assessment.theme}** ({len(g)} items): "
                       + "; ".join(f"[{s.item.title[:70]}]({s.item.url})" for s in g))
        out.append("")

    for kind in ("research", "tool", "policy"):
        sect = [s for s in d.items if s.assessment.item_type.value == kind]
        if not sect:
            continue
        out += [f"## {TYPE_BADGE[kind].split(' ', 1)[1].title()} ({len(sect)})", ""]
        for s in sect:
            a = s.assessment
            out.append(f"### {s.score}/10 · [{s.item.title}]({s.item.url})")
            meta = [TYPE_BADGE[kind], s.item.source_name]
            if s.item.published:
                meta.append(s.item.published[:10])
            meta.append(f"confidence {a.confidence}")
            meta.append(f"`{s.id}`")
            out.append(" · ".join(meta))
            out.append("")
            out.append(f"**Summary (from source):** {a.summary}")
            out.append("")
            out.append(f"> Evidence: “{a.evidence_quote}”")
            out.append("")
            out.append(f"**Why it matters (analysis):** {a.why_it_matters}")
            out.append("")
            out.append(f"**Roadmap idea (recommendation, effort {a.roadmap_idea.effort}):** "
                       f"*{a.roadmap_idea.title}* — {a.roadmap_idea.description}")
            sub = a.sub_scores
            out.append("")
            out.append(f"<sub>learner {sub.learner_fit}/3 · capability {sub.capability_fit}/3 · "
                       f"actionability {sub.actionability}/2 · evidence {sub.evidence}/2 · "
                       f"capabilities: {', '.join(a.capabilities)}</sub>")
            if s.flags:
                out.append("")
                out.append("⚠️ " + "; ".join(_flag_text(f) for f in s.flags))
            out.append("")

    out += ["---", "## Run report", ""]
    out.append("| Source | Status | Items |")
    out.append("|---|---|---|")
    for src in st.get("sources", []):
        status = "ok" if src["ok"] else f"failed: {src.get('error', '')[:80]}"
        out.append(f"| {src['name']} | {status} | {src['count']} |")
    out.append("")
    for k, label in [("duplicates", "duplicates removed (this run)"), ("already_seen", "already seen in earlier runs"),
                     ("prefiltered_out", "dropped by keyword pre-filter"), ("deferred", "deferred to next run (budget)"),
                     ("llm_failed", "LLM scoring failed (will retry next run)"), ("repaired", "LLM replies repaired after validation error"),
                     ("below_threshold", "scored below digest threshold")]:
        out.append(f"- {label}: {st.get(k, 0)}")
    u = st.get("usage", {})
    out.append(f"- LLM: `{st.get('model', '')}` — {u.get('calls', 0)} calls, {u.get('input_tokens', 0):,} input "
               f"(+{u.get('cache_read_tokens', 0):,} cached) / {u.get('output_tokens', 0):,} output tokens, "
               f"≈ ${st.get('cost_usd', 0):.3f}")
    if st.get("analyst_tools"):
        out.append("- Analyst MCP tool calls: " + ", ".join(
            f"`{t['tool']}`" + ("" if t.get("ok", True) else " (failed)") for t in st["analyst_tools"]))
    if st.get("analyst_error"):
        out.append(f"- Analyst step skipped: {st['analyst_error']}")
    out.append("")
    return "\n".join(out)


_CSS = """
body{font:16px/1.55 system-ui,-apple-system,Segoe UI,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;color:#1d1d24;background:#fbfbfd}
h1{font-size:1.6rem;margin-bottom:.2rem}h2{margin-top:2.2rem;border-bottom:2px solid #e6e4f5;padding-bottom:.3rem}
.meta{color:#666;font-size:.9rem}.card{background:#fff;border:1px solid #e7e7ef;border-radius:10px;padding:1rem 1.2rem;margin:1rem 0}
.card h3{margin:.1rem 0 .3rem;font-size:1.08rem}.score{display:inline-block;min-width:2.6rem;text-align:center;border-radius:6px;padding:0 .4rem;margin-right:.4rem;font-weight:700;color:#fff;background:#6b4fd8}
.score.mid{background:#8f86b8}.lbl{font-weight:600}.fact{color:#22222a}.rec{background:#f5f2ff;border-left:3px solid #6b4fd8;padding:.4rem .7rem;margin:.5rem 0;border-radius:4px}
blockquote{margin:.5rem 0;padding:.2rem .8rem;border-left:3px solid #ccc;color:#444;font-style:italic}.flag{color:#a2470b;font-size:.9rem}
.sub{color:#777;font-size:.82rem}table{border-collapse:collapse;font-size:.9rem}td,th{border:1px solid #ddd;padding:.25rem .5rem}
.note{background:#fffbe8;border:1px solid #f0e2a8;padding:.6rem .9rem;border-radius:8px;font-size:.92rem}a{color:#4b32b8}
"""


def render_html(d: DigestData) -> str:
    e = html.escape
    st = d.stats
    ids = _by_id(d)
    parts = [f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
             f"<title>AI &amp; Education Watch — {d.created:%Y-%m-%d}</title><style>{_CSS}</style></head><body>",
             f"<h1>NeuriX Learn · AI &amp; Education Watch</h1><div class='meta'>{d.created:%A %d %B %Y} · run #{d.run_id} · "
             f"{st.get('fetched', 0)} fetched · {st.get('new', 0)} new · {st.get('scored', 0)} scored · "
             f"{len(d.items)} shown · est. ${st.get('cost_usd', 0):.3f}</div>",
             "<p class='note'><b>Facts vs recommendations.</b> <i>Summary</i> and <i>Evidence</i> restate the source. "
             "<i>Why it matters</i> and the purple <i>Roadmap idea</i> boxes are the watch's recommendations. "
             "Relevance 0–10 = learner fit (0–3) + capability fit (0–3) + actionability (0–2) + evidence (0–2).</p>"]
    if d.report:
        parts.append(f"<h2>Top picks</h2><p><b>{e(d.report.headline)}</b></p><ol>")
        for p in d.report.top_picks:
            s = ids[p.item_id]
            parts.append(f"<li><a href='{e(s.item.url)}'>{e(s.item.title)}</a> ({s.score}/10)"
                         f"<div class='rec'>{e(p.recommendation)}</div></li>")
        parts.append("</ol>")
        if d.report.trend_note:
            parts.append(f"<p><i>Trend:</i> {e(d.report.trend_note)}</p>")
    multi = [g for g in d.groups if len(g) > 1]
    if multi:
        parts.append("<h2>Related items</h2><ul>")
        for g in multi:
            links = "; ".join(f"<a href='{e(s.item.url)}'>{e(s.item.title[:80])}</a>" for s in g)
            parts.append(f"<li><b>{e(g[0].assessment.theme)}</b> ({len(g)}): {links}</li>")
        parts.append("</ul>")
    for kind in ("research", "tool", "policy"):
        sect = [s for s in d.items if s.assessment.item_type.value == kind]
        if not sect:
            continue
        parts.append(f"<h2>{e(TYPE_BADGE[kind])} ({len(sect)})</h2>")
        for s in sect:
            a = s.assessment
            cls = "score" if s.score >= 7 else "score mid"
            flags = f"<div class='flag'>⚠️ {e('; '.join(_flag_text(f) for f in s.flags))}</div>" if s.flags else ""
            parts.append(
                f"<div class='card'><h3><span class='{cls}'>{s.score}/10</span><a href='{e(s.item.url)}'>{e(s.item.title)}</a></h3>"
                f"<div class='meta'>{e(s.item.source_name)} · {e((s.item.published or '')[:10])} · confidence {a.confidence} · id {s.id}</div>"
                f"<p class='fact'><span class='lbl'>Summary:</span> {e(a.summary)}</p>"
                f"<blockquote>“{e(a.evidence_quote)}”</blockquote>"
                f"<p><span class='lbl'>Why it matters:</span> {e(a.why_it_matters)}</p>"
                f"<div class='rec'><span class='lbl'>Roadmap idea ({a.roadmap_idea.effort}):</span> <b>{e(a.roadmap_idea.title)}</b> — {e(a.roadmap_idea.description)}</div>"
                f"<div class='sub'>learner {a.sub_scores.learner_fit}/3 · capability {a.sub_scores.capability_fit}/3 · "
                f"actionability {a.sub_scores.actionability}/2 · evidence {a.sub_scores.evidence}/2 · {e(', '.join(a.capabilities))}</div>{flags}</div>")
    parts.append("<h2>Run report</h2><table><tr><th>Source</th><th>Status</th><th>Items</th></tr>")
    for src in st.get("sources", []):
        status = "ok" if src["ok"] else "failed: " + e(src.get("error", "")[:80])
        parts.append(f"<tr><td>{e(src['name'])}</td><td>{status}</td><td>{src['count']}</td></tr>")
    parts.append("</table></body></html>")
    return "".join(parts)
