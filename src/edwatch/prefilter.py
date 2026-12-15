"""Cheap keyword pre-filter that runs before any LLM call.

News feeds and HN return plenty of items that are obviously off-topic. Scoring
them with an LLM costs money to learn nothing, so we first require some signal of
both "education" and "AI" (arXiv queries are already targeted and only need one),
then rank what is left so the per-run LLM budget goes to the likeliest items.
"""

from __future__ import annotations

import re

from edwatch.models import RawItem
from edwatch.sources.text import parse_iso

EDU = r"student|learner|pupil|school|classroom|teacher|tutor|education|edtech|k-12|k12|curricul|homework|" \
      r"grade [0-9]|middle school|high school|secondary|learning outcome|assessment|mastery|lesson"
AI = r"\bai\b|artificial intelligence|llm|language model|gpt|chatbot|machine learning|generative|" \
     r"claude|gemini|copilot|khanmigo|neural|agent|automated"
MATH = r"math|algebra|geometry|arithmetic|fraction|calculus|equation|word problem|numeracy|statistics"
BOOST = r"knowledge tracing|misconception|adaptive|personali[sz]ed|diagnostic|prerequisite|hint|socratic|" \
        r"step-by-step|feedback|voice|speech|handwriting|whiteboard|privacy|policy|guidance|canada|ontario|" \
        r"quebec|alberta|british columbia|parent"

_EDU, _AI, _MATH, _BOOST = (re.compile(p, re.I) for p in (EDU, AI, MATH, BOOST))
# ML papers say "teacher"/"student" about model distillation, not classrooms.
_ML_JARGON = re.compile(r"teacher[- ]student|student model|teacher model|(?:self-)?distillation|on-policy|"
                        r"off-policy|rollouts?", re.I)


def keyword_score(item: RawItem) -> float:
    text = _ML_JARGON.sub(" ", f"{item.title} {item.title} {item.text}")  # title counts double
    edu, ai = len(_EDU.findall(text)), len(_AI.findall(text))
    if item.source != "arxiv" and (edu == 0 or ai == 0):
        return 0.0
    if item.source == "arxiv" and edu == 0 and not _MATH.search(text):
        return 0.0
    score = min(edu, 5) + min(ai, 5) + 3 * min(len(_MATH.findall(text)), 3) + 2 * min(len(_BOOST.findall(text)), 4)
    # light popularity signal
    score += min(float(item.signals.get("points", 0) or 0) / 50, 2) + min(float(item.signals.get("stars", 0) or 0) / 50, 2)
    return score


def rank_for_scoring(items: list[RawItem], budget: int) -> tuple[list[RawItem], list[RawItem], list[RawItem]]:
    """Split into (to_score, rejected, deferred). Deferred items are on-topic but over budget:
    they are NOT marked seen, so a later run can pick them up."""
    scored = [(keyword_score(i), i) for i in items]
    rejected = [i for s, i in scored if s <= 0]
    keep = [(s, i) for s, i in scored if s > 0]

    def recency(i: RawItem) -> float:
        dt = parse_iso(i.published)
        return dt.timestamp() if dt else 0.0

    keep.sort(key=lambda p: (p[0], recency(p[1])), reverse=True)
    return [i for _, i in keep[:budget]], rejected, [i for _, i in keep[budget:]]
