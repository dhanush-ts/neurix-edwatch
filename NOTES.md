# NOTES

## Design choices

* **A pipeline, with one agentic step.** Collecting, deduplicating and filtering items should behave the same way every week, so plain code does those steps. The LLM is used only where judgement is needed: scoring each item, and the final analyst step, where it chooses its own MCP tool calls to compare this run with the watch's history.
* **Sources.** I picked them to cover the three item types with no API keys:
  * Research: arXiv, with narrow queries.
  * Tools: GitHub, Hacker News, EdSurge and the Google for Education blog.
  * Policy: K-12 Dive, Hechinger, the US Federal Register, and Google News searches on Canadian AI-in-education policy.

  Canadian ministry sites have no usable feeds (ed.gov and oecd.org also returned 403 when I tested them), so Google News is a stand-in for them.
* **Storage.** One SQLite file holds seen items, assessments, runs and feedback. It needs no server, the MCP server can read it too, and the GitHub Action carries it between runs with `actions/cache`. The trade-off: a cache that goes unused for 7 days is evicted, and the run then starts fresh. A weekly schedule only just stays inside that window, so a production setup should use a small database or an object store instead.
* **Scheduling.** GitHub Actions runs it weekly, because nothing needs hosting and the digest is committed where the team already looks. cron and a built-in loop are there as alternatives.
* **Cost control.** Several things keep the LLM bill down:
  * A keyword pre-filter drops about half the items before any LLM call.
  * Scoring is capped at `MAX_ITEMS_TO_SCORE`. On-topic items over the cap are *not* marked as seen, so the next run picks them up.
  * The system prompt is the same for every item in a run, so it is cached.
  * Scoring runs at `effort: low`.

## Prompt and context design

* **Context.** `config/product_context.md` is a short factual brief: the learners (grades 6–12 math, Canadian curricula, French), the capabilities, priorities in order, and an explicit "do not care" list. It sits in the system prompt, ahead of anything that changes, so it can be cached.
* **Scoring scale.** The model does not give a single 0–10 number. It scores four anchored sub-scores: learner fit (0–3), capability fit (0–3), actionability (0–2) and evidence (0–2). The code adds them up, so a 7 means the same thing every run, and every score can be explained by its parts.
* **Structured output.** On Claude, a JSON schema is sent as the output format. Every reply is then validated with pydantic, which enforces ranges, enums and lengths. If validation fails, the error goes back to the model for one repair round.
* **Facts vs recommendations.** `summary` may only restate the source. `why_it_matters` and `roadmap_idea` are labelled as analysis and recommendation in the digest.
* **Hallucination checks.** `evidence_quote` must be a verbatim span of the source; if it isn't, the item is flagged and loses 2 points. Numbers in the summary that the source never states are flagged too.
* **Injection.** Source text sits inside a `<source>` fence that can't be closed early, and the prompt says to treat it as data. Regex detection plus the model's own `injection_suspected` flag cap the score at 3, so a poisoned item can't rise to the top.
* **Feedback.** Items marked 👍 or 👎 in the UI (or on the CLI) go into the next run's system prompt as calibration examples, balanced between useful and not useful, with the reader's note.

## MCP: why, and the trade-offs

**Why.** The tools the agent uses (sources, history, feedback) are useful outside this pipeline too. As an MCP server, the same tools can be plugged into Claude Desktop or Claude Code, where a PM can ask "what did the watch find about knowledge tracing last month?" against the same data. It also makes the analyst step a real agent: it discovers the tool schemas at run time instead of having them hard-coded, and adding a source tool to the server makes it available to every client.

**Advantages over direct API calls:**

* One tool contract for every client.
* Isolation: a crashing fetcher can't take the pipeline down, and errors come back as data.
* The tools can be inspected and tested separately with the MCP Inspector or `tests/test_mcp_server.py`.

**Limitations:**

* An extra process and serialisation layer, about 1 second to start up.
* Harder to debug, because stdout belongs to the protocol and logs must go to stderr.
* Tool results are loosely typed JSON, so the client validates them again with pydantic.
* For fixed, deterministic collection, MCP adds indirection without adding intelligence. Direct function calls would be simpler there; I kept MCP so one interface serves the agent and the people using it.

## Evaluating recommendation quality

* Today: rubric sub-scores, grounding flags, and 👍/👎 feedback stored per item, which gives precision@digest over time.
* Next: a labelled set of about 50 items (team-judged relevant or not, and whether the idea is actionable) to track score correlation and false positives whenever the prompt or model changes. An LLM judge could also check each roadmap idea for "names a NeuriX component and a concrete action".

## With another week

* The labelled evaluation set above, and A/B comparisons of prompts and models.
* Better sources: Canadian provincial ministries (scraped), CMEC, the Office of the Privacy Commissioner, Semantic Scholar for citation signals, and ERIC.
* Embedding-based grouping and deduplication instead of comparing title words.
* A hosted database so state no longer depends on the Actions cache.
* Feedback that adjusts the scores themselves (per-theme priors), not only the few-shot examples.

## Top three roadmap ideas the watch surfaced (run of 2026-12-16)

1. **Time-based evaluation of mastery evaluation (M).** *Random Splits Overstate Knowledge Tracing* shows random learner splits inflate KT AUC by 0.5–7.2 points on future interactions. Add calendar cut-off evaluation to our mastery-model pipeline before trusting offline accuracy numbers.
2. **Frontier-based diagnostic placement (M).** *Finding Your Mastery Frontier* uses prerequisite graphs and uncertainty-minimizing question selection to cut cold-start placement questions by 24–35% in simulation. Pilot it on our grade 6–8 diagnostic with the prerequisite map, measuring question count and how many placements respect prerequisites.
3. **Calibration audit by learner cohort (S).** *Calibrated on Average, Biased for the Class* finds KT forecasts that are well calibrated overall but biased for specific classes. Audit our mastery probabilities per cohort (grade, province, language) before parents see them on the dashboard.

What I noticed: research items dominated. The policy items (Google AI opt-outs, parent distrust of classroom AI) scored 3–4, because those feeds only give short excerpts, so the model honestly marked them `insufficient_information`. **Fixed after run #1:** items from RSS and the Federal Register now get the full article (paragraph text only, via `fetch_page_text`) whenever the feed gives under 600 characters (tested live: a K-12 Dive story went from a one-line teaser to 2,500 characters of article). The next day's run (#3, which ran *before* this fix) already showed what a policy item looks like with enough text: a K-12 Dive story with a fuller excerpt, about the FTC's $1B Google settlement over AI and children's privacy, scored 6/10 and became the top pick: *review how parental consent is recorded before minors use AI tutoring*.

## Bugs the real runs caught

* **Codex rejected every MCP call in run #1.** `codex exec` runs with approval policy `never`, so the analyst's four MCP calls (`search_past_items` ×3, `get_feedback_summary`) all came back `requires approval`. The analyst still wrote its top picks, but from the items in its prompt alone, without checking history. The run report listed the calls without showing that they failed, so I didn't notice at first. Fix: pre-approve only the edwatch server (its `enabled_tools` allowlist still applies), and the run report now marks failed tool calls. In run #3, all 5 calls (`get_feedback_summary`, `search_past_items` ×2, `fetch_page_text` ×2) succeeded. `samples/2026-12-16-run1.md` is kept exactly as produced.
* **Thin policy items**: see above.

## Cost per run

* **Codex** (the sample run, ChatGPT/Codex subscription): $0 marginal cost. The tokens are still recorded: 35 calls, about 223k input + 585k cached input, and 8.4k output tokens. Most of the input is Codex's own agent prompt (about 20k tokens per call), which is the overhead of running it as a subprocess rather than calling a model API directly.

With `claude-opus-5-5` ($4 / $20 per million tokens), 40 items × (~1.8k input + ~0.5k output, thinking included) plus the analyst step comes to about **$0.30–0.60 per run**. On a free Groq or Gemini tier it is $0. Each digest's run report shows the measured tokens and cost.

## How AI tools were used

I built this with Claude Code (Claude Opus 5.5): it scaffolded the code, wrote the tests and drafted these docs. Before finalising them, I probed each source endpoint live and ran the pipeline against real data (dry run) and the test suite. OpenAI Codex is the LLM in the sample runs, driven programmatically through `codex exec --output-schema`. The README images were captured from the real UI and real digests with Playwright; the diagrams were rendered from HTML.
