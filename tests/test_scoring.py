import json

from conftest import FakeLLM, good_assessment, make_item

from edwatch.llm import LLMError, extract_json
from edwatch.scoring import build_system_prompt, score_item

QUOTE = "We study knowledge tracing for grade 7 algebra"


def test_valid_reply_scores_with_rubric_sum():
    res = score_item(FakeLLM([json.dumps(good_assessment(QUOTE))]), "sys", make_item())
    assert res.scored and res.scored.score == 9 and not res.scored.flags and not res.repaired


def test_malformed_json_is_repaired_once():
    llm = FakeLLM(["Sure! Here is the JSON: {not json", json.dumps(good_assessment(QUOTE))])
    res = score_item(llm, "sys", make_item())
    assert res.scored and res.repaired
    assert "could not be used" in llm.prompts[1]  # the error was fed back to the model


def test_schema_violation_is_repaired():
    bad = good_assessment(QUOTE, sub_scores={"learner_fit": 7, "capability_fit": 3, "actionability": 1, "evidence": 2})
    res = score_item(FakeLLM([json.dumps(bad), json.dumps(good_assessment(QUOTE))]), "sys", make_item())
    assert res.scored and res.repaired


def test_gives_up_after_two_bad_replies():
    res = score_item(FakeLLM(["nope", '{"item_type": "gossip"}']), "sys", make_item())
    assert res.scored is None and "schema validation failed" in res.error


def test_api_failure_is_reported_not_raised():
    res = score_item(FakeLLM([LLMError("rate limited after retries"), LLMError("rate limited after retries")]),
                     "sys", make_item())
    assert res.scored is None and "rate limited" in res.error


def test_ungrounded_quote_accepted_after_repair_but_flagged():
    fake = json.dumps(good_assessment("the model triples test scores"))
    res = score_item(FakeLLM([fake, fake]), "sys", make_item())
    assert res.scored and "ungrounded_quote" in res.scored.flags


def test_extract_json_handles_code_fences():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Result: {"a": 1} hope that helps') == {"a": 1}


def test_feedback_examples_reach_the_system_prompt():
    sys_prompt = build_system_prompt("CTX", [{"useful": 0, "note": "too generic", "title": "Funding round for X",
                                              "item_type": "tool", "theme": "edtech funding", "score": 6}])
    assert "NOT USEFUL" in sys_prompt and "too generic" in sys_prompt and "CTX" in sys_prompt
