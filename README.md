# edwatch: AI & education watch for NeuriX Learn

An agent that runs on a schedule. On each run it:

1. **Finds** new research, tools and policy news about AI in education. The sources are arXiv, Hacker News, GitHub, six RSS feeds (EdSurge, Hechinger, K-12 Dive, Google for Education, and two Google News searches on Canadian AI-education policy and AI math tutoring) and the US Federal Register.
2. **Filters** them for an AI maths tutor for grades 6–12 in Canada. It removes duplicates and items seen in earlier runs, applies a cheap keyword pre-filter, then has an LLM score each item against NeuriX's product context.
3. **Reports** a digest (Markdown, HTML, and optionally Slack or Discord). Each item has a title, link, two-line summary, type (research, tool or policy), a 0–10 relevance score and one roadmap idea. An agentic "analyst" step then picks the top three items, using MCP tools to check what earlier runs already found.

```
          ┌──────────────── edwatch MCP server (stdio) ────────────────┐
          │ search_arxiv  search_hackernews  search_github  fetch_rss  │
          │ search_federal_register  fetch_page_text                   │
          │ search_past_items  get_feedback_summary   (+2 resources)   │
          └───────▲───────────────────────────────────────▲────────────┘
                  │ MCP calls                             │ MCP tools, chosen by the LLM
 collect ─► clean/validate ─► dedupe (batch + history) ─► keyword pre-filter ─► enrich thin items
   ─► LLM scoring (JSON schema → pydantic → grounding check → repair once) ─► guardrails
   ─► select ≥ threshold ─► group related ─► analyst agent (tool loop) ─► digest .md/.html ─► webhooks
                                         SQLite: seen items · assessments · runs · feedback
```

## Setup (about 5 minutes)

Requirements: Python 3.11+ and [uv](https://docs.astral.sh/uv/) (or plain `pip`).

```bash
git clone <this repo> && cd <repo>
uv sync --extra dev            # or: python -m venv .venv && pip install -e ".[dev]"
cp .env.example .env           # then add an LLM key (see below)
```

**LLM key.** You need one of:

* **Claude (default):** set `ANTHROPIC_API_KEY` (or `LLM_API_KEY`) in `.env`. The default model is `claude-opus-5-5`. A run scores about 40 items, which costs roughly $0.3–0.6 (see NOTES.md).
* **OpenAI Codex, no API key** (what produced `samples/`): install the Codex CLI (`npm i -g @openai/codex`), run `codex login`, then set:
  ```
  LLM_PROVIDER=codex
  LLM_PRICE_IN_PER_MTOK=0
  LLM_PRICE_OUT_PER_MTOK=0
  ```
  Each scoring call is an ephemeral, read-only `codex exec --output-schema` session. In the analyst step, Codex is given the edwatch MCP server and calls its tools itself. A run takes about 3–4 minutes with `LLM_CONCURRENCY=6`.
* **Any OpenAI-compatible endpoint, free tiers included:** for example, with a free Groq key:
  ```
  LLM_PROVIDER=openai
  LLM_BASE_URL=https://api.groq.com/openai/v1
  LLM_MODEL=llama-3.3-70b-versatile
  LLM_API_KEY=gsk_...
  LLM_PRICE_IN_PER_MTOK=0
  LLM_PRICE_OUT_PER_MTOK=0
  ```

None of the sources need a key. `GITHUB_TOKEN` is optional and raises the GitHub search rate limit.

## Run it once

```bash
uv run edwatch run --dry-run   # fetch + dedupe + pre-filter only: no LLM, nothing saved as seen
uv run edwatch run             # full run → digests/YYYY-MM-DD-runN.md and .html (+ digests/latest.md)
uv run edwatch history         # past runs, item counts, cost
uv run edwatch ui              # http://127.0.0.1:8000: browse, filter, mark items 👍/👎
uv run edwatch feedback <item_id> not-useful --note "we already do this"
```

If you run the watch again straight away, it reports `new 0`: everything from the first run is in `data/edwatch.db` and is skipped.

## The schedule

You can schedule it in one of three ways; pick whichever suits you:

* **GitHub Actions** (`.github/workflows/watch.yml`): runs every Monday at 11:00 UTC, and on demand from the *Run workflow* button. The workflow runs the offline tests and then the watch. It keeps the SQLite state between runs with `actions/cache`, so deduplication works across runs, and it commits the digest to `digests/`. To set it up, add the repository secret `ANTHROPIC_API_KEY` (or `LLM_API_KEY` plus the `LLM_PROVIDER`, `LLM_BASE_URL` and `LLM_MODEL` variables). `SLACK_WEBHOOK_URL` and `DISCORD_WEBHOOK_URL` are optional.
* **cron**: `0 7 * * 1 cd /path/to/repo && uv run edwatch run >> data/logs/cron.log 2>&1`
* **Built-in loop**: `uv run edwatch schedule --every 24` runs now and then every 24 hours. If a run fails, the loop logs it and carries on.

## The MCP integration: how to reproduce it

All source access and history lookups go through the MCP server in `src/edwatch/mcp_server.py`. The pipeline starts it as a subprocess and talks to it over stdio (`src/edwatch/mcp_client.py`). It never imports the fetchers directly.

* **Collection:** the pipeline calls the source tools concurrently, one call per configured query or feed (`config/sources.toml`).
* **Enrichment:** items whose feed gave almost no text are passed to `fetch_page_text`.
* **Analyst agent** (`src/edwatch/analyst.py`): the tool list is *discovered* from the server through `list_tools`, filtered to `search_past_items`, `get_feedback_summary` and `fetch_page_text`, and handed to the LLM. The model decides which tools to call; the calls go back through the same MCP session and are listed in the digest's run report. Any item id the model makes up is dropped.

To try it yourself:

```bash
uv run pytest tests/test_mcp_server.py -q                     # starts the real server over stdio
npx @modelcontextprotocol/inspector uv run edwatch mcp          # click through the tools in a browser
```

Or add it to Claude Desktop / Claude Code and ask questions against the watch's own history:

```json
{ "mcpServers": { "edwatch": { "command": "uv", "args": ["--directory", "/path/to/repo", "run", "edwatch", "mcp"] } } }
```

NOTES.md explains why I chose MCP and what it costs compared with direct API calls.

## Basic checks

`uv run pytest -q` runs 29 tests in about a minute. They need no network or API key: a fake LLM and a fake MCP toolbox stand in, except in the MCP test, which starts the real server.

| Check | Where it is tested |
|---|---|
| Duplicates: canonical URLs (tracking params, `www`, arXiv versions), Google News publisher suffixes, near-duplicate titles, items seen in earlier runs | `tests/test_dedupe.py` |
| Unreliable or missing data: items with no title or a non-http link are dropped; thin sources are flagged and enriched | `test_pipeline.py::test_missing_title_or_bad_url_is_dropped`, `test_guardrails.py::test_thin_source_flagged` |
| Prompt injection: pattern detection, the `<source>` fence can't be broken, hidden zero-width characters are stripped, and the score is capped at 3 | `tests/test_guardrails.py` |
| Grounding: the evidence quote must appear verbatim in the source, and numbers the source doesn't contain are flagged | `tests/test_guardrails.py`, `test_scoring.py` |
| Malformed LLM output: invalid JSON or a schema violation gets one repair round with the error fed back, then the item is skipped and retried next run | `tests/test_scoring.py`, `test_pipeline.py::test_items_whose_scoring_failed_are_retried_next_run` |
| API failures: a failing source is reported in the digest while the run continues; LLM rate-limit and outage errors are caught per item; bad credentials stop the run early with a clear message | `test_pipeline.py::test_source_failure_is_reported_and_run_continues`, `test_scoring.py::test_api_failure_is_reported_not_raised` |
| Feedback reaches the next run's prompt | `test_scoring.py::test_feedback_examples_reach_the_system_prompt` |

Logs are written to `data/logs/edwatch.log`.

## Layout

```
config/sources.toml          what to watch (queries, feeds)
config/product_context.md    what NeuriX is; injected into the scoring prompt
src/edwatch/
  mcp_server.py, mcp_client.py   MCP tools + stdio client
  sources/                       fetchers (arXiv, HN, GitHub, RSS, Federal Register), HTTP retry
  dedupe.py, prefilter.py        duplicate detection, keyword pre-filter
  prompts.py, scoring.py         rubric prompt, validation, repair
  guardrails.py                  injection / grounding checks
  llm.py                         Anthropic + OpenAI-compatible providers, usage & cost
  analyst.py                     agentic top-picks step
  grouping.py, digest.py, deliver.py, web.py, store.py, pipeline.py, cli.py
tests/                           offline checks
samples/                         example output
```

## Sample output

`samples/2026-12-16-run1.md` / `.html` come from a real run using the Codex provider: 75 items fetched from 23 source queries, 4 duplicates, 37 pre-filtered out, 34 scored, 0 failures, 11 in the digest, and 4 MCP tool calls by the analyst. Running again straight away gave `new 0 | already seen 71`. `samples/dry-run-2026-12-16.txt` is the matching dry run.

Demo video: not recorded.
