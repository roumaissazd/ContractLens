import json
from pathlib import Path

from contractlens.extractor import extract_clauses, extract_file, quote_in_text
from contractlens.llm import FakeLLM
from contractlens.models import Clause

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "service_agreement.txt"


def answer(*items):
    return json.dumps({"items": list(items)})


def item(type_, quote, party="Customer", **extra):
    return {"type": type_, "party": party, "summary": "s", "quote": quote, **extra}


def test_valid_item_is_verified_and_located():
    clause = Clause(id="c1", page=3, heading="Article 3", text="The Customer shall pay 10 EUR.")
    llm = FakeLLM([answer(item("obligation", "The Customer shall pay 10 EUR", amount="10 EUR"))])

    result = extract_clauses([clause], llm)

    assert len(result.items) == 1
    found = result.items[0]
    assert found.verified and found.page == 3 and found.clause_id == "c1"
    assert result.warnings == []


def test_hallucinated_quote_is_flagged():
    clause = Clause(id="c1", page=1, text="The Customer shall pay 10 EUR.")
    llm = FakeLLM([answer(item("obligation", "The Supplier shall pay 1 million EUR."))])

    result = extract_clauses([clause], llm)

    assert result.items[0].verified is False
    assert result.warnings[0].kind == "unverified_quote"


def test_invalid_json_is_retried_once():
    clause = Clause(id="c1", page=1, text="The Customer shall pay.")
    llm = FakeLLM(["not json", answer(item("obligation", "The Customer shall pay."))])

    result = extract_clauses([clause], llm)

    assert len(llm.calls) == 2
    assert "previous answer was invalid" in llm.calls[1][1]
    assert len(result.items) == 1


def test_invalid_json_twice_gives_a_warning():
    clause = Clause(id="c1", page=1, text="x")
    result = extract_clauses([clause], FakeLLM(["oops", '{"items": [{"type": "unknown"}]}']))
    assert result.items == [] and result.warnings[0].kind == "invalid_json"


def test_personal_data_never_reaches_the_llm_but_is_restored():
    clause = Clause(id="c1", page=1, text="Notices are sent to legal@acme.example.")
    llm = FakeLLM([answer(item("obligation", "Notices are sent to [EMAIL_1].", party="Parties"))])

    result = extract_clauses([clause], llm)

    assert "legal@acme.example" not in llm.calls[0][1]
    assert result.items[0].quote == "Notices are sent to legal@acme.example."
    assert result.items[0].verified


def test_markdown_fences_are_accepted():
    clause = Clause(id="c1", page=1, text="The Customer may terminate.")
    llm = FakeLLM(["```json\n" + answer(item("right", "The Customer may terminate.")) + "\n```"])
    assert extract_clauses([clause], llm).items[0].verified


def test_duplicates_are_removed():
    clauses = [Clause(id=f"c{i}", page=1, text="The Customer shall pay.") for i in (1, 2)]
    same = answer(item("obligation", "The Customer shall pay."))
    assert len(extract_clauses(clauses, FakeLLM([same, same])).items) == 1


def test_sample_contract_flags_the_injection():
    result = extract_file(SAMPLE, FakeLLM([]))
    kinds = [w.kind for w in result.warnings]
    assert "prompt_injection" in kinds
    assert result.source == "service_agreement.txt"


def test_quote_matching_ignores_case_spaces_and_curly_quotes():
    assert quote_in_text("the customer’s  FEE", "The Customer's fee is due.")
    assert not quote_in_text("", "anything")
