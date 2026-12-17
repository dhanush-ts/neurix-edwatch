# NeuriX Learn · AI & Education Watch — 2026-12-17

_Run #3 · 75 items fetched from 23 sources · 22 new · 11 scored by the LLM · 2 in this digest · est. LLM cost $0.000_

> **How to read this.** *Summary* and *Evidence* restate the source (facts). *Why it matters* and *Roadmap idea* are the watch's recommendations (opinion). Relevance is 0–10: learner fit (0–3) + capability fit (0–3) + actionability (0–2) + evidence (0–2).

## This week's top picks

**This week’s roadmap discussion should focus on parent control over AI access for minors.**

1. **[Schools, and parents, can turn off AI in Google Search under $1B settlement with FTC](https://www.k12dive.com/news/schools-and-parents-can-turn-off-ai-in-google-search-under-1b-settlement/886084/)** (6/10, policy)  
   _Recommendation:_ Review how the parent dashboard records consent and lets parents control access to the NeuriX voice tutor, especially for learners under 13.

## Tool (1)

### 5/10 · [Sachinshekhar82/MathMirror-AI](https://github.com/Sachinshekhar82/MathMirror-AI)
🛠️ tool · GitHub · 2026-12-16 · confidence low · `a43876bb3ad20e8c`

**Summary (from source):** MathMirror-AI is described as an adaptive AI mathematics tutor. The description mentions misconception diagnosis and personalized learning strategies.

> Evidence: “Adaptive AI mathematics tutor with misconception diagnosis and personalized learning strategies”

**Why it matters (analysis):** Misconception diagnosis aligns with NeuriX’s guided practice and diagnostic assessment, but the description gives no implementation details or results.

**Roadmap idea (recommendation, effort S):** *Test misconception prompts in guided practice* — Create a small guided practice test set of grades 6–8 math errors and check whether the tutor identifies the misconception before offering a hint.

<sub>learner 2/3 · capability 2/3 · actionability 1/2 · evidence 0/2 · capabilities: diagnostic_assessment, guided_practice_hints</sub>

## Policy (1)

### 6/10 · [Schools, and parents, can turn off AI in Google Search under $1B settlement with FTC](https://www.k12dive.com/news/schools-and-parents-can-turn-off-ai-in-google-search-under-1b-settlement/886084/)
🏛️ policy · K-12 Dive · 2026-12-16 · confidence medium · `480bc998d7297f73`

**Summary (from source):** The title says schools and parents can turn off AI in Google Search under a $1B settlement with the FTC. The text says the FTC alleged Google violated a children’s privacy law by integrating Gemini into Google Search without parental consent.

> Evidence: “The Federal Trade Commission said Google violated a children’s privacy law in integrating Gemini into Google Search without parental consent.”

**Why it matters (analysis):** The reported consent issue is relevant to NeuriX’s AI tutor for minors, although the source gives no details about the settlement’s requirements or applicable law.

**Roadmap idea (recommendation, effort S):** *Review parent consent controls* — In the safety/privacy component, audit how parental consent is recorded before minors use AI tutoring and identify any missing controls.

<sub>learner 2/3 · capability 2/3 · actionability 1/2 · evidence 1/2 · capabilities: safety_privacy_policy</sub>

---
## Run report

| Source | Status | Items |
|---|---|---|
| arXiv: abs:"intelligent tutoring" OR abs:"AI tu | ok | 1 |
| arXiv: abs:"knowledge tracing" OR abs:"mastery  | ok | 8 |
| arXiv: (abs:"math" OR abs:"mathematics") AND (a | ok | 1 |
| arXiv: abs:"misconception" AND (abs:"student" O | ok | 0 |
| Hacker News: AI tutor | ok | 1 |
| Hacker News: AI education | ok | 4 |
| Hacker News: math tutor | ok | 0 |
| Hacker News: edtech LLM | ok | 0 |
| Hacker News: Khanmigo | ok | 0 |
| Hacker News: students ChatGPT | ok | 0 |
| GitHub: ai tutor math | ok | 8 |
| GitHub: knowledge tracing | ok | 8 |
| GitHub: intelligent tutoring system | ok | 8 |
| GitHub: math word problem llm | ok | 1 |
| GitHub: education llm benchmark | ok | 2 |
| RSS: EdSurge | ok | 7 |
| RSS: The Hechinger Report | ok | 7 |
| RSS: K-12 Dive | ok | 10 |
| RSS: Google for Education blog | ok | 1 |
| RSS: Google News: AI education policy Canada | ok | 3 |
| RSS: Google News: AI math tutoring | ok | 1 |
| Federal Register: "artificial intelligence" education | ok | 2 |
| Federal Register: "artificial intelligence" students | ok | 2 |

- duplicates removed (this run): 3
- already seen in earlier runs: 50
- dropped by keyword pre-filter: 11
- deferred to next run (budget): 0
- LLM scoring failed (will retry next run): 0
- LLM replies repaired after validation error: 0
- scored below digest threshold: 9
- LLM: `codex (default model)` — 12 calls, 157,118 input (+170,854 cached) / 2,937 output tokens, ≈ $0.000
- Analyst MCP tool calls: `get_feedback_summary`, `search_past_items`, `search_past_items`, `fetch_page_text`, `fetch_page_text`
