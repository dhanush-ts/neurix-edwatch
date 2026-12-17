"""A small local UI: browse past digests, filter items, mark them useful / not useful.

Feedback is stored in SQLite and fed back into the scoring prompt on the next run
(see Store.feedback_examples and prompts.feedback_block).
"""

from __future__ import annotations

from flask import Flask, abort, redirect, render_template_string, request, send_file, url_for

from edwatch.config import Settings
from edwatch.store import Store

PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>edwatch</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{font:15px/1.5 system-ui,Segoe UI,sans-serif;max-width:1000px;margin:1.5rem auto;padding:0 1rem;color:#1d1d24}
form.filters{display:flex;gap:.5rem;flex-wrap:wrap;align-items:center;background:#f4f3fb;padding:.6rem;border-radius:8px}
.item{border:1px solid #e5e5ee;border-radius:8px;padding:.7rem 1rem;margin:.7rem 0}
.score{font-weight:700;color:#fff;background:#6b4fd8;border-radius:5px;padding:0 .4rem;margin-right:.3rem}
.meta{color:#666;font-size:.85rem}.rec{background:#f5f2ff;padding:.3rem .6rem;border-left:3px solid #6b4fd8;margin:.4rem 0}
.fb button{cursor:pointer;border:1px solid #ccc;background:#fff;border-radius:5px;padding:.1rem .5rem}
.fb .on{background:#dff3e4;border-color:#5a9}.fb .off{background:#fbe3e3;border-color:#c77}.flag{color:#a2470b;font-size:.85rem}
nav a{margin-right:.3rem}nav .run{margin-right:1rem;white-space:nowrap}
</style></head><body>
<h1>AI &amp; Education Watch</h1>
<nav><b>Runs:</b> <a href="{{ url_for('index') }}">all</a>
{% for r in runs[:12] %}<span class="run"><a href="{{ url_for('index', run=r.id) }}">#{{ r.id }} {{ r.started[:10] }}</a>
{%- if r.digest_path %} (<a href="{{ url_for('digest', run_id=r.id) }}" style="margin:0">digest</a>){% endif %}</span>{% endfor %}</nav>
<form class="filters" method="get">
 <input type="hidden" name="run" value="{{ run or '' }}">
 <select name="type"><option value="">all types</option>
  {% for t in ['research','tool','policy'] %}<option {{ 'selected' if t==type }}>{{ t }}</option>{% endfor %}</select>
 <label>min score <input name="min" type="number" min="0" max="10" value="{{ min_score }}" style="width:4em"></label>
 <input name="q" placeholder="search text / theme" value="{{ q or '' }}">
 <label><input type="checkbox" name="digest" value="1" {{ 'checked' if digest_only }}> in digest only</label>
 <button>Filter</button> <span class="meta">{{ rows|length }} items</span>
</form>
{% for r in rows %}{% set s = r.scored %}{% set a = s.assessment %}
<div class="item">
 <div><span class="score">{{ s.score }}/10</span><a href="{{ s.item.url }}" target="_blank">{{ s.item.title }}</a></div>
 <div class="meta">{{ a.item_type.value }} · {{ s.item.source_name }} · theme “{{ a.theme }}” · run #{{ r.run_id }} · {{ s.id }}</div>
 <div>{{ a.summary }}</div>
 <div class="rec"><b>{{ a.roadmap_idea.title }}</b> ({{ a.roadmap_idea.effort }}) — {{ a.roadmap_idea.description }}</div>
 {% if s.flags %}<div class="flag">⚠️ {{ s.flags|join(', ') }}</div>{% endif %}
 <form class="fb" method="post" action="{{ url_for('feedback', item_id=s.id) }}">
  <input type="hidden" name="back" value="{{ request.full_path }}">
  <button name="v" value="1" class="{{ 'on' if r.useful == 1 }}">👍 useful</button>
  <button name="v" value="0" class="{{ 'off' if r.useful == 0 }}">👎 not useful</button>
  <input name="note" placeholder="optional note" value="{{ r.note or '' }}" size="40">
 </form>
</div>{% endfor %}
</body></html>"""


def create_app(settings: Settings) -> Flask:
    app = Flask(__name__)
    store = Store(settings.db_path)

    @app.get("/")
    def index():
        run = request.args.get("run", type=int)
        rows = store.scored_items(
            run_id=run, item_type=request.args.get("type") or None,
            min_score=request.args.get("min", default=0, type=int), query=request.args.get("q") or None,
            digest_only=bool(request.args.get("digest")), limit=300)
        return render_template_string(
            PAGE, rows=rows, runs=store.runs(), run=run, type=request.args.get("type"),
            min_score=request.args.get("min", default=0, type=int), q=request.args.get("q"),
            digest_only=bool(request.args.get("digest")))

    @app.post("/feedback/<item_id>")
    def feedback(item_id: str):
        if not store.get_scored(item_id):
            abort(404)
        store.set_feedback(item_id, request.form.get("v") == "1", request.form.get("note", ""))
        back = request.form.get("back") or url_for("index")
        return redirect(back if back.startswith("/") else url_for("index"))

    @app.get("/digest/<int:run_id>")
    def digest(run_id: int):
        for r in store.runs(500):
            if r["id"] == run_id and r["digest_path"]:
                html_path = r["digest_path"].removesuffix(".md") + ".html"
                return send_file(html_path)
        abort(404)

    return app
