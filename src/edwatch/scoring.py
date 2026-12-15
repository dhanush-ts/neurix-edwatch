"""Score one item with the LLM, validate the output, and apply guardrails.

Per item:  build prompt -> call -> parse JSON -> pydantic validate -> grounding check
           -> on any failure, one repair round with the error message -> guardrails.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from pydantic import ValidationError

from edwatch.guardrails import apply_guardrails, detect_injection, quote_is_grounded, wrap_untrusted
from edwatch.llm import LLM, LLMError, extract_json
from edwatch.models import ASSESSMENT_JSON_SCHEMA, Assessment, RawItem, ScoredItem
from edwatch.prompts import REPAIR_USER, SCORING_SYSTEM, SCORING_USER, feedback_block

log = logging.getLogger(__name__)

SOURCE_CHAR_LIMIT = 2500  # ~600 tokens; abstracts fit, long pages are cut (and the prompt says so)


@dataclass
class ScoreResult:
    scored: ScoredItem | None
    error: str | None = None
    repaired: bool = False


def build_system_prompt(product_context: str, feedback_examples: list[dict]) -> str:
    return SCORING_SYSTEM.format(product_context=product_context.strip(),
                                 feedback_block=feedback_block(feedback_examples))


def source_text_for(item: RawItem) -> str:
    text = item.text
    if len(text) > SOURCE_CHAR_LIMIT:
        text = text[:SOURCE_CHAR_LIMIT] + " [...truncated]"
    return text


def parse_assessment(raw: str, item: RawItem, source_text: str) -> Assessment:
    """Raise ValueError with a message the model can act on."""
    try:
        data = extract_json(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"reply was not valid JSON ({e.msg})") from e
    if not isinstance(data, dict):
        raise ValueError("reply was JSON but not an object")
    try:
        a = Assessment.model_validate(data)
    except ValidationError as e:
        problems = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()[:6])
        raise ValueError(f"schema validation failed: {problems}") from e
    if not quote_is_grounded(a.evidence_quote, f"{item.title} {source_text}"):
        raise ValueError(f"evidence_quote {a.evidence_quote[:80]!r} is not an exact substring of the source")
    return a


def score_item(llm: LLM, system: str, item: RawItem) -> ScoreResult:
    source_text = source_text_for(item)
    user = SCORING_USER.format(source_block=wrap_untrusted(item, source_text))
    if detect_injection(f"{item.title} {source_text}"):
        log.warning("injection pattern in %s (%s)", item.id, item.title[:60])

    last_err = ""
    raw = ""
    for attempt in range(2):
        prompt = user if attempt == 0 else f"{user}\n\n{REPAIR_USER.format(error=last_err)}"
        try:
            raw = llm.json_call(system, prompt, ASSESSMENT_JSON_SCHEMA)
        except LLMError as e:
            last_err = str(e)
            continue
        try:
            a = parse_assessment(raw, item, source_text)
        except ValueError as e:
            last_err = str(e)
            log.info("item %s attempt %d invalid: %s", item.id, attempt + 1, last_err)
            # After the repair round, accept a schema-valid answer with an ungrounded quote,
            # but let the guardrails flag and penalise it.
            if attempt == 1 and "evidence_quote" in last_err:
                try:
                    a = Assessment.model_validate(extract_json(raw))
                except (ValidationError, ValueError):
                    break
            else:
                continue
        score, flags = apply_guardrails(item, source_text, a)
        return ScoreResult(ScoredItem(item=item, assessment=a, score=score, flags=flags), repaired=attempt > 0)
    return ScoreResult(None, error=last_err or "unknown error")
