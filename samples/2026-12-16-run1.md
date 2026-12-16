# NeuriX Learn · AI & Education Watch — 2026-12-16

_Run #1 · 75 items fetched from 23 sources · 71 new · 34 scored by the LLM · 11 in this digest · est. LLM cost $0.000_

> **How to read this.** *Summary* and *Evidence* restate the source (facts). *Why it matters* and *Roadmap idea* are the watch's recommendations (opinion). Relevance is 0–10: learner fit (0–3) + capability fit (0–3) + actionability (0–2) + evidence (0–2).

## This week's top picks

**This week’s roadmap discussion should focus on testing whether NeuriX’s diagnostic and mastery estimates hold up in practice.**

1. **[Random Splits Overstate Knowledge Tracing](https://arxiv.org/abs/2612.17303v1)** (9/10, research)  
   _Recommendation:_ Add calendar cut-off tests to the mastery evaluation pipeline and compare model rankings with random-split results.
2. **[Finding Your Mastery Frontier: Prerequisite Graphs for Shorter Cold-Start Placement on Generated Course Ontologies](https://arxiv.org/abs/2612.15994v1)** (9/10, research)  
   _Recommendation:_ Pilot frontier-based question selection in diagnostic assessments using real grades 6–8 responses; measure question count and prerequisite-valid placement.
3. **[Calibrated on Average, Biased for the Class: Peer-Informed Recalibration of Knowledge-Tracing Forecasts](https://arxiv.org/abs/2612.17188v1)** (9/10, research)  
   _Recommendation:_ Audit mastery evaluation calibration by learner cohort before considering peer-informed recalibration for a future school channel.

## Research (7)

### 9/10 · [Random Splits Overstate Knowledge Tracing](https://arxiv.org/abs/2612.17303v1)
📄 research · arXiv · 2026-12-10 · confidence high · `6a93a74291dac355`

**Summary (from source):** The paper introduces KT-Timeline, a protocol that compares knowledge tracing models trained with random learner splits against models trained only on interactions before a calendar cut-off. Across five public benchmarks, the standard split produced AUC scores 0.5 to 7.2 points higher on future interactions, and the authors release code to regenerate the splits.

> Evidence: “the standard split gives AUC that is 0.5 to 7.2 points higher on these future interactions”

**Why it matters (analysis):** NeuriX’s mastery evaluation depends on predicting what a learner knows. A timeline-based test could reveal whether its offline accuracy estimate holds for learners’ future interactions and whether model rankings change under deployment conditions.

**Roadmap idea (recommendation, effort M):** *Add timeline-based mastery evaluation* — In the mastery evaluation pipeline, compare the current learner split with a global calendar cut-off on the same future interactions; include an amount-matched training control and report any change in model ranking.

<sub>learner 2/3 · capability 3/3 · actionability 2/2 · evidence 2/2 · capabilities: mastery_evaluation, diagnostic_assessment</sub>

### 9/10 · [Finding Your Mastery Frontier: Prerequisite Graphs for Shorter Cold-Start Placement on Generated Course Ontologies](https://arxiv.org/abs/2612.15994v1)
📄 research · arXiv · 2026-12-10 · confidence high · `53252a0007ac9cee`

**Summary (from source):** The paper studies cold-start placement on generated prerequisite graphs using uncertainty-minimization question selection to estimate a learner’s mastery frontier without prior response history. In paired simulations on three course graphs, the method reduced average questions by 35.3%, 24.1%, and 29.1% relative to selecting among skills independently, while changes in prerequisite-valid release precision and frontier recall stayed below 0.1 percentage point.

> Evidence: “The results support UMQS as a promising operating point for efficient initial placement, though our diagnostic findings are synthetic and corpus-dependent.”

**Why it matters (analysis):** NeuriX’s diagnostic and prerequisite map could use this question-selection method to shorten initial math placement while checking that learners are assigned skills whose prerequisites they have mastered. The reported gains need validation on real grades 6–8 responses.

**Roadmap idea (recommendation, effort M):** *Test frontier-based diagnostic selection* — In the diagnostic component, implement UMQS over a grades 6–8 prerequisite map and compare question count, prerequisite-valid placement, and frontier recall against the current item-selection approach using learner responses.

<sub>learner 2/3 · capability 3/3 · actionability 2/2 · evidence 2/2 · capabilities: diagnostic_assessment, prerequisite_mapping, mastery_evaluation</sub>

### 9/10 · [Calibrated on Average, Biased for the Class: Peer-Informed Recalibration of Knowledge-Tracing Forecasts](https://arxiv.org/abs/2612.17188v1)
📄 research · arXiv · 2026-12-10 · confidence high · `777fdb502b65cc12`

**Summary (from source):** The paper reports that knowledge-tracing forecasts calibrated across pooled responses can still overestimate or underestimate outcomes for individual classes. It reports that peer-informed recalibration improved Brier scores across six model families on 2,803 untouched students, reduced error covariance among classmates, and replicated its directional predictions on Eedi.

> Evidence: “PIR lowered the Brier score of every model on 2,803 untouched students and removed 63-91% of the error covariance among classmates”

**Why it matters (analysis):** Class-level forecast errors could distort NeuriX’s mastery estimates and adaptive item selection. The method offers a concrete evaluation and recalibration approach, though its use of classmates’ outcomes may fit a school channel better than today’s parent-focused product.

**Roadmap idea (recommendation, effort M):** *Audit mastery calibration by cohort* — In mastery evaluation, compare predicted and observed correctness by assignment and learner cohort, then test a frozen-model recalibration layer using prior learner and same-content forecast errors. Add class-level peer errors if classroom data becomes available.

<sub>learner 2/3 · capability 3/3 · actionability 2/2 · evidence 2/2 · capabilities: mastery_evaluation, diagnostic_assessment</sub>

### 8/10 · [Multi-level Equivalent Parallel Exam Papers Generation via Heterogeneous Graph-based Reinforcement Learning](https://arxiv.org/abs/2612.15129v1)
📄 research · arXiv · 2026-12-09 · confidence medium · `491099db42e5a6d0`

**Summary (from source):** The paper proposes GRL-EPG, a heterogeneous graph-based reinforcement learning framework for generating distinct exam papers intended to be equivalent in assessment quality. It models student-question interactions, question-knowledge mappings, and knowledge texts, and reports experiments on three real-world datasets with code and datasets available.

> Evidence: “Extensive experiments on three real-world datasets demonstrate that GRL-EPG achieves state-of-the-art performance while maintaining strong multi-level equivalence.”

**Why it matters (analysis):** Its measures of difficulty, discrimination, and knowledge coverage could help NeuriX evaluate whether alternate diagnostic forms assess the same skills comparably. The source does not identify a grades 6–12 math setting, so transfer needs testing.

**Roadmap idea (recommendation, effort M):** *Test parallel diagnostic forms* — In the diagnostic component, generate alternate forms from questions mapped to prerequisite skills, then compare difficulty, discrimination, and knowledge coverage across forms using the paper’s proposed measures.

<sub>learner 1/3 · capability 3/3 · actionability 2/2 · evidence 2/2 · capabilities: diagnostic_assessment, mastery_evaluation, prerequisite_mapping</sub>

### 7/10 · [lorm-labs/sensus-bench-1.0](https://github.com/lorm-labs/sensus-bench-1.0)
📄 research · GitHub · 2026-12-10 · confidence medium · `95ac91d9a92e6d59`

**Summary (from source):** SENSUS Bench 1.0 contains synthetic tutoring conversations for fine-tuning. It also offers a 76-case evaluation kit for responses to learners’ reasoning about fractions and decimals.

> Evidence: “a 76-case evaluation kit for replying to a learner's reasoning about fractions and decimals”

**Why it matters (analysis):** Fractions and decimals are relevant to NeuriX’s math learners. The evaluation kit could help test whether the guided practice tutor responds usefully to a learner’s reasoning, though the description gives no results or details about case quality.

**Roadmap idea (recommendation, effort S):** *Evaluate fraction and decimal replies* — Add the 76 cases to guided practice/hints evaluation and review tutor replies for mathematical correctness and useful responses to learner reasoning.

<sub>learner 2/3 · capability 2/3 · actionability 2/2 · evidence 1/2 · capabilities: guided_practice_hints, tutor_quality_evaluation</sub>

### 6/10 · [The Fast-Fooding of Mathematics Education](https://arxiv.org/abs/2612.17890v1)
📄 research · arXiv · 2026-12-11 · confidence medium · `99490f8427066e3b`

**Summary (from source):** The paper examines how answer-generating tools can supply mathematical results while skipping the reasoning behind them, and traces six historical phases of this pattern. It uses five undergraduate examples to show how dependencies can be made explicit and assessable, and offers an evidence-ranked harm taxonomy and six design principles.

> Evidence: “Each example is redesigned to make dependency explicit and assessable.”

**Why it matters (analysis):** The focus on preserving reasoning could inform NeuriX’s guided practice and hints, though the examples are undergraduate and the supplied text gives no evaluation results for grades 6–12.

**Roadmap idea (recommendation, effort S):** *Test reasoning checks in guided practice* — Add a small set of middle-school math hints that ask learners to identify the rule or assumption behind each step before revealing an answer, then compare the quality of their explanations with existing hints.

<sub>learner 2/3 · capability 2/3 · actionability 1/2 · evidence 1/2 · capabilities: guided_practice_hints, mastery_evaluation</sub>

### 5/10 · [Code$\times$KT: A Unified Framework for Programming Knowledge Tracing by Bridging Code Semantics and Collaborative Signals](https://arxiv.org/abs/2612.18091v1)
📄 research · arXiv · 2026-12-11 · confidence medium · `d2bb5e8d9b6a55d6`

**Summary (from source):** Code$\times$KT is a framework for predicting performance on programming questions from students’ code submission histories. It measures semantic changes between adjacent submissions, combines code semantics with collaborative signals, and reports improved performance for four knowledge tracing models on four real-world datasets.

> Evidence: “Experimental results on four real-world datasets show that Code$\times$KT enables four mainstream KT models to achieve new state-of-the-art performance.”

**Why it matters (analysis):** The focus is programming rather than grades 6–12 math, but tracking meaningful changes between attempts could inform NeuriX’s mastery evaluation of multi-step math work. Transfer to math responses remains untested in the source.

**Roadmap idea (recommendation, effort M):** *Test attempt-change features in mastery evaluation* — Add features that capture meaningful changes between successive student math attempts, then compare mastery prediction with the current model on NeuriX practice data.

<sub>learner 1/3 · capability 2/3 · actionability 1/2 · evidence 1/2 · capabilities: mastery_evaluation</sub>

## Tool (4)

### 6/10 · [dszymanskiq/whiteboard-ai-tutor](https://github.com/dszymanskiq/whiteboard-ai-tutor)
🛠️ tool · GitHub · 2026-12-13 · confidence medium · `a973c30c02f14183`

**Summary (from source):** The repository describes itself as an AI math tutor with an interactive whiteboard. The listing shows a public repository with a README, an MIT license, and 21 commits.

> Evidence: “An AI math tutor with an interactive whiteboard.”

**Why it matters (analysis):** The repository overlaps with NeuriX Learn’s math tutor and whiteboard, but the provided text gives no implementation details or evidence of tutoring quality. It may be useful as a small prototype reference.

**Roadmap idea (recommendation, effort S):** *Inspect whiteboard interaction patterns* — Review the repository’s whiteboard flow and test one interaction pattern in a NeuriX whiteboard prototype for worked math examples.

<sub>learner 2/3 · capability 2/3 · actionability 1/2 · evidence 1/2 · capabilities: whiteboard_multimodal</sub>

### 6/10 · [gavss-creat/Ai4edu-math](https://github.com/gavss-creat/Ai4edu-math)
🛠️ tool · GitHub · 2026-12-15 · confidence medium · `f7ee1255c2fd167f`

**Summary (from source):** The GitHub item describes a 100% offline high-school math AI tutor. Its description lists Xiaomi-OCR-0, MiniCPM5-15B LES 1.0, Tauri v2, Paper Builder, and 2D Visual Math Input.

> Evidence: “100% offline High-School Math AI Tutor (Xiaomi-OCR-0 + MiniCPM5-15B LES 1.0, Tauri v2, Paper Builder & 2D Visual Math Input)”

**Why it matters (analysis):** The offline design and visual math input could inform NeuriX’s whiteboard and privacy work, but the description gives no implementation details or results to evaluate.

**Roadmap idea (recommendation, effort S):** *Test offline visual math input* — In the whiteboard, test whether the repo’s 2D visual math input can capture and interpret a small set of high-school math expressions offline.

<sub>learner 3/3 · capability 2/3 · actionability 1/2 · evidence 0/2 · capabilities: whiteboard_multimodal, safety_privacy_policy</sub>

### 5/10 · [098sujalkumar/edututor-socratic-llm](https://github.com/098sujalkumar/edututor-socratic-llm)
🛠️ tool · GitHub · 2026-12-10 · confidence medium · `e577ca90f0f81a32`

**Summary (from source):** The repository describes parameter-efficient Socratic LoRA fine-tuning of Qwen2.5-0.5B-Instruct for offline K-12 education. Its description mentions benchmarks, a FastAPI web studio, and an IEEE research paper, but provides no results or implementation details.

> Evidence: “Parameter-Efficient Socratic LoRA Fine-Tuning of Qwen2.5-0.5B-Instruct for Offline K-12 Education”

**Why it matters (analysis):** The stated Socratic tutoring approach relates directly to NeuriX's guided math practice, and the small offline model may be relevant to tutor cost and latency. The supplied text gives no math-specific results or evidence of tutoring quality, so its usefulness remains uncertain.

**Roadmap idea (recommendation, effort S):** *Test a small Socratic tutor baseline* — In guided practice/hints, compare the repository's model with NeuriX's current tutor on a small set of grades 6–8 math misconceptions, scoring hint quality, answer leakage, latency, and cost.

<sub>learner 2/3 · capability 2/3 · actionability 1/2 · evidence 0/2 · capabilities: guided_practice_hints, tutor_quality_evaluation, cost_latency</sub>

### 5/10 · [nadermaleki/math-tutor](https://github.com/nadermaleki/math-tutor)
🛠️ tool · GitHub · 2026-12-11 · confidence low · `4085bba67f8dd91b`

**Summary (from source):** The source identifies a public GitHub repository named math-tutor, described as “AI Math Tutor.” Its listing shows 32 commits and files including app.py and curriculum.json.

> Evidence: “math-tutor Public Notifications”

**Why it matters (analysis):** The repository is related to AI math tutoring, but the excerpt gives no details about learner ages, tutoring methods, results, or whether the app works. Its usefulness to NeuriX is therefore uncertain.

**Roadmap idea (recommendation, effort S):** *Review curriculum mapping* — Inspect the repository’s curriculum.json and test whether its structure offers a useful pattern for NeuriX’s curriculum alignment component.

<sub>learner 2/3 · capability 1/3 · actionability 1/2 · evidence 1/2 · capabilities: guided_practice_hints, curriculum_alignment</sub>

---
## Run report

| Source | Status | Items |
|---|---|---|
| arXiv: abs:"intelligent tutoring" OR abs:"AI tu | ok | 1 |
| arXiv: abs:"knowledge tracing" OR abs:"mastery  | ok | 9 |
| arXiv: (abs:"math" OR abs:"mathematics") AND (a | ok | 1 |
| arXiv: abs:"misconception" AND (abs:"student" O | ok | 0 |
| Hacker News: AI tutor | ok | 0 |
| Hacker News: AI education | ok | 3 |
| Hacker News: math tutor | ok | 0 |
| Hacker News: edtech LLM | ok | 0 |
| Hacker News: Khanmigo | ok | 0 |
| Hacker News: students ChatGPT | ok | 0 |
| GitHub: ai tutor math | ok | 8 |
| GitHub: knowledge tracing | ok | 8 |
| GitHub: intelligent tutoring system | ok | 8 |
| GitHub: math word problem llm | ok | 1 |
| GitHub: education llm benchmark | ok | 3 |
| RSS: EdSurge | ok | 6 |
| RSS: The Hechinger Report | ok | 7 |
| RSS: K-12 Dive | ok | 10 |
| RSS: Google for Education blog | ok | 0 |
| RSS: Google News: AI education policy Canada | ok | 2 |
| RSS: Google News: AI math tutoring | ok | 2 |
| Federal Register: "artificial intelligence" education | ok | 3 |
| Federal Register: "artificial intelligence" students | ok | 3 |

- duplicates removed (this run): 4
- already seen in earlier runs: 0
- dropped by keyword pre-filter: 37
- deferred to next run (budget): 0
- LLM scoring failed (will retry next run): 0
- LLM replies repaired after validation error: 0
- scored below digest threshold: 23
- LLM: `codex (default model)` — 35 calls, 222,948 input (+584,887 cached) / 8,387 output tokens, ≈ $0.000
- Analyst MCP tool calls: `search_past_items`, `search_past_items`, `search_past_items`, `get_feedback_summary`
