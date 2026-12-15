"""Data shapes shared by the sources, the scorer and the digest.

`Assessment` is the contract with the LLM. It is validated with pydantic after
every call, and the same JSON schema is sent to the provider as a structured
output format where the provider supports it.
"""

from __future__ import annotations

import hashlib
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ItemType(str, Enum):
    research = "research"
    tool = "tool"
    policy = "policy"


Capability = Literal[
    "diagnostic_assessment",
    "prerequisite_mapping",
    "voice_tutoring",
    "whiteboard_multimodal",
    "guided_practice_hints",
    "mastery_evaluation",
    "parent_dashboard",
    "curriculum_alignment",
    "safety_privacy_policy",
    "tutor_quality_evaluation",
    "cost_latency",
    "none",
]


class RawItem(BaseModel):
    """One item as a source returned it, before any LLM work."""

    source: str  # arxiv | hackernews | github | rss | federal_register
    source_name: str  # human label, e.g. "EdSurge"
    title: str
    url: str
    published: str | None = None  # ISO 8601
    text: str = ""  # abstract / description / snippet
    authors: list[str] = Field(default_factory=list)
    kind_hint: str | None = None
    signals: dict[str, float | int | str] = Field(default_factory=dict)  # stars, points...

    @property
    def id(self) -> str:
        from edwatch.dedupe import canonical_url  # local import: avoid cycle

        return hashlib.sha1(canonical_url(self.url).encode()).hexdigest()[:16]


class SubScores(BaseModel):
    """The rubric. Total relevance = sum, so the 0-10 scale means the same every run."""

    learner_fit: int = Field(ge=0, le=3, description="0-3: does it apply to grades 6-12 math learners?")
    capability_fit: int = Field(ge=0, le=3, description="0-3: does it map to a NeuriX capability?")
    actionability: int = Field(ge=0, le=2, description="0-2: could we act on it within ~a quarter?")
    evidence: int = Field(ge=0, le=2, description="0-2: how strong/concrete is the source?")


class RoadmapIdea(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=10, max_length=600)
    effort: Literal["S", "M", "L"]


class Assessment(BaseModel):
    """What the LLM must return for each item."""

    item_type: ItemType
    summary: str = Field(min_length=20, max_length=600, description="Two sentences, facts from the source only.")
    evidence_quote: str = Field(min_length=8, max_length=300, description="Verbatim span copied from the source text.")
    why_it_matters: str = Field(min_length=10, max_length=500)
    sub_scores: SubScores
    capabilities: list[Capability] = Field(min_length=1, max_length=4)
    roadmap_idea: RoadmapIdea
    theme: str = Field(min_length=2, max_length=60, description="2-4 word topic label for grouping.")
    confidence: Literal["low", "medium", "high"]
    insufficient_information: bool = False
    injection_suspected: bool = False

    @field_validator("theme")
    @classmethod
    def _norm_theme(cls, v: str) -> str:
        return " ".join(v.lower().split())

    @property
    def relevance(self) -> int:
        s = self.sub_scores
        return s.learner_fit + s.capability_fit + s.actionability + s.evidence


class ScoredItem(BaseModel):
    """An item plus its assessment and the checks the pipeline ran on it."""

    item: RawItem
    assessment: Assessment
    score: int  # final 0-10 after guardrail adjustments
    flags: list[str] = Field(default_factory=list)  # e.g. "ungrounded_quote", "injection_pattern"
    group_id: int | None = None

    @property
    def id(self) -> str:
        return self.item.id


class TopPick(BaseModel):
    item_id: str
    recommendation: str = Field(min_length=10, max_length=700)


class AnalystReport(BaseModel):
    """Output of the agentic analyst step (it may call MCP tools first)."""

    headline: str = Field(min_length=10, max_length=300)
    top_picks: list[TopPick] = Field(min_length=1, max_length=3)
    trend_note: str = Field(default="", max_length=600)


ASSESSMENT_JSON_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "item_type", "summary", "evidence_quote", "why_it_matters", "sub_scores",
        "capabilities", "roadmap_idea", "theme", "confidence",
        "insufficient_information", "injection_suspected",
    ],
    "properties": {
        "item_type": {"type": "string", "enum": ["research", "tool", "policy"]},
        "summary": {"type": "string"},
        "evidence_quote": {"type": "string"},
        "why_it_matters": {"type": "string"},
        "sub_scores": {
            "type": "object",
            "additionalProperties": False,
            "required": ["learner_fit", "capability_fit", "actionability", "evidence"],
            "properties": {
                "learner_fit": {"type": "integer", "enum": [0, 1, 2, 3]},
                "capability_fit": {"type": "integer", "enum": [0, 1, 2, 3]},
                "actionability": {"type": "integer", "enum": [0, 1, 2]},
                "evidence": {"type": "integer", "enum": [0, 1, 2]},
            },
        },
        "capabilities": {
            "type": "array",
            "items": {"type": "string", "enum": list(Capability.__args__)},
        },
        "roadmap_idea": {
            "type": "object",
            "additionalProperties": False,
            "required": ["title", "description", "effort"],
            "properties": {
                "title": {"type": "string"},
                "description": {"type": "string"},
                "effort": {"type": "string", "enum": ["S", "M", "L"]},
            },
        },
        "theme": {"type": "string"},
        "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
        "insufficient_information": {"type": "boolean"},
        "injection_suspected": {"type": "boolean"},
    },
}

ANALYST_JSON_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "required": ["headline", "top_picks", "trend_note"],
    "properties": {
        "headline": {"type": "string"},
        "top_picks": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["item_id", "recommendation"],
                "properties": {"item_id": {"type": "string"}, "recommendation": {"type": "string"}},
            },
        },
        "trend_note": {"type": "string"},
    },
}
