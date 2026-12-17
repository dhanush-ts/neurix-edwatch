<div align="center">

<img src="docs/assets/hero.png" alt="edwatch: an AI agent that tells a maths-tutor team what matters in AI & education, and what to build next" width="100%">

<br>

![Python](https://img.shields.io/badge/python-3.11+-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-server%20%2B%20client-6b4fd8)
![LLM](https://img.shields.io/badge/LLM-Claude%20%7C%20Codex%20%7C%20OpenAI--compatible-d9480f)
![Tests](https://img.shields.io/badge/tests-33%20passing-2b8a6e)
![Schedule](https://img.shields.io/badge/runs-weekly%20via%20GitHub%20Actions-24292f?logo=githubactions&logoColor=white)
![Cost](https://img.shields.io/badge/cost%20per%20run-%240%20(Codex)%20%C2%B7%20~%240.30--0.60%20(Opus)-555)

**[What it does](#-what-it-does)** ·
**[Quick start](#-quick-start-5-minutes)** ·
**[How it works](#-how-it-works)** ·
**[MCP](#-the-mcp-integration)** ·
**[Scoring](#-how-items-are-scored)** ·
**[Guardrails](#%EF%B8%8F-guardrails-basic-checks)** ·
**[Real results](#-real-results)** ·
**[Reference](#-reference)**

</div>

---

## 💡 What it does

**NeuriX Learn** is an adaptive AI maths tutor for Grades 6–12 on Canadian curricula. Every week a lot gets published about AI in education: research papers, open-source tools, policy news. Nobody on a small team has time to read it all.

**edwatch** reads it for them. On each run it:

| | Step | In plain words |
|---|---|---|
| 🔎 | **Find** | Searches arXiv, GitHub, Hacker News, 6 education news feeds and the US Federal Register (23 searches, no API keys needed). |
| 🧹 | **Filter** | Drops duplicates and anything shown in an earlier week, then a free keyword pass removes obvious noise. |
| 🧠 | **Judge** | An LLM reads each remaining item next to a brief about NeuriX, scores it 0–10 on a fixed rubric, and writes a grounded summary plus one roadmap idea. |
| 🛡️ | **Check** | Code verifies the LLM's work: the evidence quote must really be in the source, no invented numbers, prompt-injection attempts are capped, and malformed output is repaired or rejected. |
| 🕵️ | **Pick** | An agent with MCP tools compares this week with the watch's history and the team's 👍/👎 feedback, then chooses the top 3. |
| 📬 | **Deliver** | A Markdown + HTML digest (optionally to Slack/Discord) and a small web UI where the team rates items. Those ratings tune next week's scoring. |

Here is the top of a real digest it produced (`samples/2026-12-16-run1.html`):

<img src="docs/assets/digest-html.png" alt="Top of a real digest: header with run stats, a facts-vs-recommendations legend and the top 3 picks" width="100%">

### Each item, explained

<img src="docs/assets/digest-card.png" alt="One digest item with score, summary, evidence quote, why it matters, roadmap idea and sub-scores" width="100%">

| Field | What it is | Fact or opinion? |
|---|---|---|
| **9/10** | Relevance score: the sum of 4 sub-scores, shown at the bottom of the card | computed by code |
| **Title + link** | The original item | fact |
| **Type** | `research` · `tool` · `policy` | LLM classification |
| **Summary** | Two sentences restating the source, nothing added | **fact** |
| **“Quote”** | A verbatim sentence from the source that backs the summary. Code checks it really is there. | **fact** |
| **Why it matters** | How it relates to NeuriX's learners and features | *analysis* |
| **Roadmap idea (S/M/L)** | One concrete thing to try, with an effort size | *recommendation* |
| **learner 2/3 · capability 3/3 …** | The rubric breakdown, plus the NeuriX features it touches | LLM judgement, summed by code |

---

## 🎬 60-second tour

<img src="docs/assets/terminal.gif" alt="Terminal: a real run fetches 75 items and scores 34; an immediate re-run finds 0 new items; history; tests pass" width="100%">

> These are the real numbers from the runs in `samples/`. A second run straight after the first finds **0 new items**: everything already shown is remembered in SQLite.

---

## 🚀 Quick start (5 minutes)

**You need:** Python 3.11+ and [uv](https://docs.astral.sh/uv/getting-started/installation/) (`pip install uv`). No source needs an API key.

```bash
git clone https://github.com/dhanush-ts/neurix-edwatch.git
cd neurix-edwatch
uv sync --extra dev          # creates .venv and installs everything (locked versions)
cp .env.example .env         # Windows: copy .env.example .env
```

**Pick an LLM.** Set it in `.env`. Any one of these works:

| Option | Put in `.env` | Cost | Notes |
|---|---|---|---|
| **A. Claude** (default) | `ANTHROPIC_API_KEY=sk-ant-...` | ~$0.30–0.60 / run | `claude-opus-5-5`, JSON-schema structured output, prompt caching. Best quality. |
| **B. OpenAI Codex** (no API key) | `LLM_PROVIDER=codex`<br>`LLM_PRICE_IN_PER_MTOK=0`<br>`LLM_PRICE_OUT_PER_MTOK=0` | $0 extra on a ChatGPT/Codex plan | Needs the Codex CLI: `npm i -g @openai/codex`, then `codex login`. **This produced the samples.** |
| **C. Any OpenAI-compatible API** | `LLM_PROVIDER=openai`<br>`LLM_BASE_URL=https://api.groq.com/openai/v1`<br>`LLM_MODEL=llama-3.3-70b-versatile`<br>`LLM_API_KEY=gsk_...` | free tiers exist | Groq, OpenRouter, GLM, Together, a local Ollama… |

**Run it:**

```bash
uv run edwatch run --dry-run   # 1. safe preview: fetch + dedupe + filter, no LLM, nothing saved
uv run edwatch run             # 2. the real thing → digests/<date>-run<N>.md and .html
uv run edwatch ui              # 3. open http://127.0.0.1:8000 to browse and rate items
```

Open `digests/latest.md` (or the `.html` next to it) to read the digest. That's it.

<details>
<summary><b>Without uv (plain pip)</b></summary>

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
edwatch run --dry-run
```
</details>

---

## 🧭 How it works

<img src="docs/assets/architecture.png" alt="Architecture: the edwatch MCP server on top; nine steps from Collect to Deliver; SQLite, the schedule and LLM providers underneath" width="100%">

**Design rule:** plain code for everything that should behave the same every week (fetching, deduplicating, filtering, checking). The LLM only does what needs judgement (scoring, and choosing the top picks).

### One run, step by step

| # | Step | What happens | Code |
|---|---|---|---|
| ① | **Collect** | 23 searches run in parallel **through the MCP server**: 4 arXiv queries, 6 Hacker News, 5 GitHub, 6 RSS feeds, 2 Federal Register. A source that fails is reported and the run carries on. | `pipeline.collect` · `sources/` |
| ② | **Dedupe** | *Within the run:* same canonical URL (tracking params, `www`, arXiv `v2` stripped), same title (publisher suffix removed), or near-identical title. *Across runs:* anything already in SQLite is skipped. | `dedupe.py` · `store.py` |
| ③ | **Pre-filter** | A free keyword score ranks items for relevance (with a trap list, e.g. ML “teacher–student distillation” isn't about teachers). The top 40 go to the LLM; on-topic overflow waits for next run instead of being lost. | `prefilter.py` |
| ④ | **Enrich** | If a feed gave only a teaser, the full article is fetched via the MCP `fetch_page_text` tool (paragraphs only, no menus). | `pipeline.enrich_thin` |
| ⑤ | **Score** | One LLM call per item, 4–6 in parallel. Strict JSON, validated with pydantic; one repair round if invalid. | `scoring.py` · `prompts.py` |
| ⑥ | **Guardrails** | Evidence quote must be verbatim in the source (−2 if not); invented numbers flagged; injection caps the score at 3; thin sources cap at 5. | `guardrails.py` |
| ⑦ | **Group** | Related items (same theme, or overlapping titles) are clustered so the digest doesn't repeat itself. | `grouping.py` |
| ⑧ | **Analyst agent** | The LLM gets MCP tools discovered from the server (`search_past_items`, `get_feedback_summary`, `fetch_page_text`), decides which to call, and writes the top 3. Any item ID it invents is dropped. | `analyst.py` |
| ⑨ | **Deliver** | `.md` + `.html` digest with a run report, `latest.md`, optional Slack/Discord, results saved for the UI. | `digest.py` · `deliver.py` |

```mermaid
sequenceDiagram
    autonumber
    participant S as ⏰ Schedule
    participant P as edwatch pipeline
    participant M as 🔌 edwatch MCP server
    participant W as 🌐 arXiv · GitHub · HN · RSS · FedReg
    participant L as 🧠 LLM
    participant D as 🗄️ SQLite
    S->>P: edwatch run
    P->>M: spawn over stdio, list_tools
    par 23 source calls
        P->>M: search_arxiv / fetch_rss / ...
        M->>W: HTTP (retries, backoff)
        W-->>M: raw items
        M-->>P: {ok, items} or {ok:false, error}
    end
    P->>D: skip items seen in earlier runs
    P->>P: dedupe · keyword pre-filter · enrich
    loop each item (parallel)
        P->>L: product brief + rubric + feedback + fenced item
        L-->>P: JSON assessment
        P->>P: validate · repair once · guardrails
    end
    P->>L: analyst prompt + MCP tool list
    L->>M: search_past_items / get_feedback_summary / fetch_page_text
    M->>D: query history & feedback
    M-->>L: results
    L-->>P: top 3 picks
    P->>D: save items, scores, run stats
    P-->>S: digests/date-runN.md + .html (+ Slack/Discord)
```

---

## 🔌 The MCP integration

All source access and all history lookups go through **one MCP server** (`src/edwatch/mcp_server.py`, built with FastMCP). The pipeline is an MCP *client*: it starts the server over stdio and never imports the fetchers directly.

| Tool | Used by | Does |
|---|---|---|
| `search_arxiv` · `search_hackernews` · `search_github` · `fetch_rss` · `search_federal_register` | pipeline (collect) | Fetch and normalise new items |
| `fetch_page_text` | pipeline (enrich) + agent | Article body of a URL, paragraphs only |
| `search_past_items` | agent, you | Search everything the watch has scored, by text, type or score |
| `get_feedback_summary` | agent, you | Which themes the team found useful or not |
| 📄 `edwatch://product-context` · `edwatch://sources` | any client | The NeuriX brief and the watched sources |

**Why MCP.** These tools are useful beyond the pipeline. As an MCP server, the *same* tools serve three clients without any glue code:

1. **The scheduled pipeline** calls the source tools in a fixed, predictable way.
2. **The analyst agent** gets the tool list *discovered from the server* and decides itself what to call. With Codex, Codex connects to the server directly.
3. **People**: a PM can plug it into Claude Desktop and ask *“what has the watch found about knowledge tracing?”* (below).

**Trade-offs, honestly:**

| ✅ Gains | ⚠️ Costs |
|---|---|
| One tool contract for every client | An extra process + JSON layer (~1 s startup) |
| A crashing fetcher can't take down the run; errors come back as data | stdout belongs to the protocol, so all logging must go to stderr |
| Tools can be tested on their own (`tests/test_mcp_server.py`, MCP Inspector) | Results are loose JSON, so the client validates them again |
| Adding a source means adding one tool | For fixed collection it's indirection without intelligence; I kept it so one interface serves the agent *and* people |

Full reasoning is in [NOTES.md](NOTES.md#mcp-why-and-the-trade-offs).

### Use it from Claude Desktop

Add this to `claude_desktop_config.json`. On Windows: `%APPDATA%\Claude\claude_desktop_config.json`. On macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`.

```json
{
  "mcpServers": {
    "edwatch": {
      "command": "C:\\path\\to\\neurix-edwatch\\.venv\\Scripts\\python.exe",
      "args": ["-m", "edwatch.mcp_server"],
      "env": { "PYTHONPATH": "C:\\path\\to\\neurix-edwatch\\src", "PYTHONIOENCODING": "utf-8" }
    }
  }
}
```

(macOS/Linux: `"command": "/path/to/neurix-edwatch/.venv/bin/python"`.) Fully quit Claude Desktop from the tray or menu bar, start it again, and try:

> *“Use edwatch to find what the watch has scored about knowledge tracing, and summarise the roadmap ideas.”*
> *“Search arXiv through edwatch for papers on math misconceptions from the last 14 days.”*
> *“Which themes has the team marked useful so far?”*

<details>
<summary><b>Other ways to try the MCP server</b></summary>

```bash
uv run pytest tests/test_mcp_server.py -q                 # starts the real server over stdio and calls it
npx @modelcontextprotocol/inspector uv run edwatch mcp      # click through the tools in a browser
claude mcp add edwatch -- uv --directory /path/to/repo run edwatch mcp   # Claude Code
```
</details>

---

## 🎯 How items are scored

The LLM never gives a bare “7/10”. It scores **four anchored sub-scores**, and code adds them up, so a 7 means the same thing every week:

| Sub-score | Range | Question it answers |
|---|---|---|
| **Learner fit** | 0–3 | Is it about Grade 6–12 maths learners (or directly transferable)? |
| **Capability fit** | 0–3 | Does it touch something NeuriX builds: diagnostics, mastery tracking, hints, whiteboard, curriculum alignment, parent dashboard, safety/privacy? |
| **Actionability** | 0–2 | Could the team do something with it in the next quarter? |
| **Evidence** | 0–2 | How solid is it: results and data, or a bare announcement? |

**Context-aware.** The system prompt contains [`config/product_context.md`](config/product_context.md): who the learners are, what NeuriX can do, current priorities, and an explicit *do-not-care* list (higher-ed-only research, AI model launches with no education angle, funding and marketing news). Edit that file and the scoring follows.

**Facts kept apart from recommendations.** `summary` may only restate the source. `why_it_matters` and `roadmap_idea` are labelled as analysis and recommendation in every digest.

**Learns from you.** Items marked 👍/👎 in the UI go into the next run's prompt as calibration examples, balanced between useful and not useful, with your note.

<img src="docs/assets/web-ui-demo.gif" alt="Web UI: filter to research items scoring 7 or more, add a note, click useful, and the button turns green" width="100%">

Prompts are in [`src/edwatch/prompts.py`](src/edwatch/prompts.py); design notes are in [NOTES.md](NOTES.md#prompt-and-context-design).

---

## 🛡️ Guardrails (basic checks)

| Risk | What edwatch does | Tested in |
|---|---|---|
| **Duplicates** | Canonical URLs (tracking params, `www`, arXiv versions), Google News publisher suffixes, near-duplicate titles, and items seen in earlier runs | `tests/test_dedupe.py` |
| **Missing / unreliable data** | Items without a title or http link are dropped. Teasers get the full article. Still-thin sources are flagged and capped at 5. | `test_pipeline.py`, `test_guardrails.py`, `test_enrich.py` |
| **Prompt injection** | Source text sits in a `<source>` fence that can't be closed early; hidden zero-width/bidi characters are stripped; pattern detection and the model's own flag cap the score at 3 | `tests/test_guardrails.py` |
| **Hallucination** | The evidence quote must appear verbatim (−2 points if not); numbers the source never states are flagged | `test_guardrails.py`, `test_scoring.py` |
| **Malformed LLM output** | Schema validation → one repair round with the error fed back → else the item is skipped and retried next run | `tests/test_scoring.py`, `test_pipeline.py` |
| **API failures** | HTTP retries with backoff and `Retry-After`; a failing source is reported while the run continues; LLM errors are caught per item; bad credentials stop early with a clear message | `test_pipeline.py`, `test_scoring.py` |
| **Agent tool failures** | Failed MCP calls are marked `(failed)` in the run report; invented item IDs are dropped | `tests/test_codex.py` |

```bash
uv run pytest -q     # 33 tests, ~1 min, no network or API key (a fake LLM and fake MCP stand in; one test starts the real server)
```

---

## 📊 Real results

<img src="docs/assets/run-funnel.png" alt="Run funnel: 75 fetched, 71 new, 34 sent to the LLM, 11 in the digest, 3 top picks" width="100%">

| Sample | What it shows |
|---|---|
| [`samples/2026-12-16-run1.md`](samples/2026-12-16-run1.md) · [.html](samples/2026-12-16-run1.html) | First real run (Codex): 75 fetched → 34 scored → 11 in the digest, 0 LLM failures, 0 repairs |
| [`samples/2026-12-17-run3.md`](samples/2026-12-17-run3.md) · [.html](samples/2026-12-17-run3.html) | Next day: only new items are scored (22 new, 50 already seen); the agent makes 5 successful MCP calls; a policy item becomes the top pick |
| [`samples/dry-run-2026-12-16.txt`](samples/dry-run-2026-12-16.txt) | What the dry run prints |

<img src="docs/assets/digest-policy-card.png" alt="A policy item from run 3: FTC settlement letting schools and parents turn off AI in Google Search, scored 6/10" width="100%">

### 🏆 Top 3 roadmap ideas the watch surfaced

1. **Time-based evaluation of mastery models (M)**: *Random Splits Overstate Knowledge Tracing* shows random learner splits inflate accuracy by 0.5–7.2 AUC points on future data. Test our mastery model with a calendar cut-off.
2. **Frontier-based diagnostic placement (M)**: *Finding Your Mastery Frontier* uses the prerequisite graph to cut placement questions by 24–35% in simulation. Pilot it on the Grade 6–8 diagnostic.
3. **Calibration audit by learner cohort (S)**: *Calibrated on Average, Biased for the Class* finds forecasts calibrated overall but biased per class. Check mastery probabilities per grade, province and language.

What the real runs taught me, including two bugs they caught and fixed, is in [NOTES.md](NOTES.md#bugs-the-real-runs-caught).

---

## ⏰ Scheduling

| Option | How | Best for |
|---|---|---|
| **GitHub Actions** (included) | [`.github/workflows/watch.yml`](.github/workflows/watch.yml) runs every **Monday 11:00 UTC** and on the *Run workflow* button: tests → watch → commit the digest to `digests/`. SQLite state persists via `actions/cache`, so dedupe works across weeks. | the team; nothing to host |
| **cron** | `0 7 * * 1 cd /path/to/repo && uv run edwatch run >> data/logs/cron.log 2>&1` | a server |
| **Built-in loop** | `uv run edwatch schedule --every 168` (runs now, then every 168 h; a failed run is logged and the loop continues) | a laptop or container |

**GitHub Actions setup:** *Settings → Secrets and variables → Actions* → add `ANTHROPIC_API_KEY` (or `LLM_API_KEY`, plus the variables `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_MODEL`). `SLACK_WEBHOOK_URL` / `DISCORD_WEBHOOK_URL` are optional. Codex can't run in CI because it needs your personal login; use it locally with cron or `edwatch schedule`.

---

## 📚 Reference

<details>
<summary><b>CLI commands</b></summary>

| Command | Does |
|---|---|
| `edwatch run` | One full run: collect → score → digest |
| `edwatch run --dry-run` | Collect, dedupe and pre-filter only. No LLM, nothing marked seen. |
| `edwatch schedule [--every HOURS]` | Run now, then repeatedly |
| `edwatch ui [--port 8000]` | Web UI: browse, filter, 👍/👎 with notes, open past digests |
| `edwatch feedback <item_id> useful\|not-useful [--note "..."]` | Rate an item from the terminal (IDs are printed on every digest card) |
| `edwatch history [--limit 20]` | Past runs with counts and cost |
| `edwatch mcp` | Serve the MCP server on stdio |
| `-v` | Debug logging (always written to `data/logs/edwatch.log`) |

Prefix them with `uv run`, or activate `.venv`.
</details>

<details>
<summary><b>Configuration (<code>.env</code>)</b></summary>

| Variable | Default | Meaning |
|---|---|---|
| `LLM_PROVIDER` | `anthropic` | `anthropic` · `codex` · `openai` |
| `LLM_MODEL` | `claude-opus-5-5` | Model name (Codex: blank = Codex default) |
| `LLM_API_KEY` / `ANTHROPIC_API_KEY` | | Key for the provider (not needed for Codex) |
| `LLM_BASE_URL` | | For `openai`: the compatible endpoint |
| `LLM_PRICE_IN_PER_MTOK` / `_OUT_` | known for Claude | USD per million tokens, for the cost line; `0` for free tiers |
| `LLM_CONCURRENCY` | `4` | Parallel scoring calls |
| `LOOKBACK_DAYS` | `7` | How far back sources are searched |
| `MAX_ITEMS_TO_SCORE` | `40` | LLM budget per run; overflow waits for next run |
| `MIN_SCORE_IN_DIGEST` | `5` | Threshold to appear in the digest |
| `MAX_ITEMS_IN_DIGEST` | `15` | Cap on digest length |
| `ANALYST_ENABLED` | `true` | Turn the agentic top-picks step on/off |
| `GITHUB_TOKEN` | | Optional, raises the GitHub search rate limit |
| `SLACK_WEBHOOK_URL` / `DISCORD_WEBHOOK_URL` | | Optional delivery |
| `DIGEST_DIR` / `DATA_DIR` | `digests` / `data` | Output and state folders |
| `SCHEDULE_EVERY_HOURS` | `24` | Default interval for `edwatch schedule` |

**What to watch** lives in [`config/sources.toml`](config/sources.toml) (queries and feeds); **what NeuriX cares about** lives in [`config/product_context.md`](config/product_context.md). Both are plain text, so no code changes are needed.
</details>

<details>
<summary><b>Project layout</b></summary>

```
config/
  sources.toml              what to watch: queries and feeds
  product_context.md        what NeuriX is; injected into the scoring prompt
src/edwatch/
  mcp_server.py             the MCP server (8 tools, 2 resources)
  mcp_client.py             stdio client used by the pipeline (with an audit trail)
  pipeline.py               the run: collect → dedupe → filter → enrich → score → analyst → deliver
  sources/                  fetchers (arXiv, HN, GitHub, RSS, Federal Register), HTTP retries, text cleaning
  dedupe.py  prefilter.py   duplicate detection, keyword pre-filter
  prompts.py scoring.py     rubric prompt, validation, repair
  guardrails.py             injection, grounding and thin-source checks
  llm.py                    Anthropic · Codex · OpenAI-compatible providers, usage and cost
  analyst.py                agentic top-picks step over MCP tools
  grouping.py digest.py deliver.py web.py store.py cli.py config.py models.py
tests/                      33 offline tests
samples/                    real digests from real runs
digests/                    where new digests land (latest.md = most recent)
docs/assets/                images in this README
.github/workflows/watch.yml the weekly schedule
NOTES.md                    design choices, MCP trade-offs, prompt design, cost, lessons
```
</details>

<details>
<summary><b>Cost</b></summary>

* **Codex** on a ChatGPT/Codex plan: $0 extra. Run #1 used 35 calls ≈ 223k input + 585k cached + 8.4k output tokens; most of the input is Codex's own ~20k-token agent prompt.
* **Claude Opus 5.5** ($4 / $20 per M tokens): 40 items × (~1.8k in + ~0.5k out) + the analyst step ≈ **$0.30–0.60 per run**, less with prompt caching.
* **Free tiers** (Groq, Gemini via OpenAI-compatible endpoints): $0.

Every digest's run report shows the measured tokens and estimated cost.
</details>

<details>
<summary><b>Troubleshooting</b></summary>

| Symptom | Fix |
|---|---|
| `codex is not logged in` | Run `codex login` |
| Every source fails | Check your internet / proxy; the run report lists each source's error |
| `new 0` on every run | Working as intended: you already saw those items. Delete `data/edwatch.db` to start fresh. |
| Claude Desktop doesn't show edwatch | Use absolute paths in the config, then fully quit Desktop (tray/menu bar) and reopen. Logs: `%APPDATA%\Claude\logs\mcp-server-edwatch.log` |
| Odd characters on Windows | Set `PYTHONIOENCODING=utf-8` (the CLI does this for its own output) |
</details>

---

## ✅ Assignment checklist

| Requirement | Where |
|---|---|
| ≥ 3 real sources | 5 kinds, 23 searches: [`config/sources.toml`](config/sources.toml) |
| Runs on a schedule | GitHub Actions weekly · cron · `edwatch schedule` |
| Dedupe + skip already-seen items | `dedupe.py` + SQLite history (re-run → `new 0`) |
| LLM summary + relevance score | `scoring.py`, 4-part rubric, validated JSON |
| Title, link, 2-line summary, type, score, roadmap idea | every digest card |
| Delivered where people read it | Markdown/HTML committed to the repo, Slack/Discord, web UI |
| Meaningful MCP integration + why + trade-offs | [MCP section](#-the-mcp-integration), [NOTES.md](NOTES.md) |
| Context-aware, consistent, validated scoring | product brief in prompt, anchored sub-scores, pydantic + repair |
| Grounded summaries, facts vs recommendations | verbatim-quote check, labelled sections |
| Checks: duplicates, missing data, injection, malformed output, API failures | [Guardrails](#%EF%B8%8F-guardrails-basic-checks) + 33 tests |
| *Nice to have:* UI + feedback, feedback improves scoring, grouping, tests + logging, cost | all included |
| README, `.env.example`, real sample, NOTES.md, clean history | ✔ |

<div align="center"><sub>Built with Claude Code (Opus 5.5) · scored by OpenAI Codex in the samples · images captured from the real UI and digests</sub></div>
