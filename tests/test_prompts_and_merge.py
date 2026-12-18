import json

import pytest

from contractlens.extractor import extract_clauses
from contractlens.llm import FakeLLM
from contractlens.models import Clause
from contractlens.prompts import PROMPTS, system_prompt

CLAUSE = Clause(id="c1", page=2, text="The Customer shall pay 100 EUR within 30 days.")
QUOTE = "The Customer shall pay 100 EUR within 30 days."


def two_types_same_sentence():
    return json.dumps({"items": [
        {"type": "deadline", "party": "Customer", "summary": "s", "quote": QUOTE,
         "time_limit": "within 30 days"},
        {"type": "obligation", "party": "Customer", "summary": "s", "quote": QUOTE, "amount": "100 EUR"},
    ]})


def test_same_sentence_is_merged_into_one_item_without_losing_fields():
    result = extract_clauses([CLAUSE], FakeLLM([two_types_same_sentence()]))

    assert len(result.items) == 1
    item = result.items[0]
    assert item.type.value == "obligation"  # obligation beats deadline
    assert item.time_limit == "within 30 days" and item.amount == "100 EUR"
    assert item.verified and item.page == 2


def test_no_merge_keeps_the_baseline_behaviour():
    result = extract_clauses([CLAUSE], FakeLLM([two_types_same_sentence()]), merge=False)
    assert len(result.items) == 2


def test_penalty_has_priority_over_obligation():
    quote = "The Supplier shall pay a penalty of 10 EUR per day."
    clause = Clause(id="c1", page=1, text=quote)
    answer = json.dumps({"items": [
        {"type": "obligation", "party": "Supplier", "summary": "s", "quote": quote},
        {"type": "penalty", "party": "Supplier", "summary": "s", "quote": quote},
    ]})
    assert extract_clauses([clause], FakeLLM([answer])).items[0].type.value == "penalty"


def test_chosen_prompt_is_sent_and_recorded():
    llm = FakeLLM([])
    result = extract_clauses([CLAUSE], llm, prompt="v1")
    assert llm.calls[0][0] == PROMPTS["v1"]
    assert result.prompt == "v1"


def test_v2_is_the_default_and_forbids_duplicates():
    llm = FakeLLM([])
    extract_clauses([CLAUSE], llm)
    assert llm.calls[0][0] == PROMPTS["v2"]
    assert "Never return the same sentence twice" in PROMPTS["v2"]


def test_unknown_prompt_version_is_rejected():
    with pytest.raises(ValueError, match="v9"):
        system_prompt("v9")
