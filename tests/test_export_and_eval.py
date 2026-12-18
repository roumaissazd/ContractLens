import importlib.util
import json
from pathlib import Path

from openpyxl import load_workbook

from contractlens.export import to_excel, to_json
from contractlens.models import ContractItem, ExtractionResult, ItemType

ROOT = Path(__file__).resolve().parent.parent


def sample_result():
    return ExtractionResult(
        source="x.pdf",
        model="fake",
        items=[
            ContractItem(type=ItemType.OBLIGATION, party="A", summary="s", quote="q1", verified=True),
            ContractItem(type=ItemType.PENALTY, party="B", summary="s", quote="q2", page=2),
        ],
    )


def test_json_export_round_trips(tmp_path):
    path = tmp_path / "out.json"
    to_json(sample_result(), path)
    assert ExtractionResult.model_validate_json(path.read_text(encoding="utf-8")).items[1].page == 2


def test_excel_export_has_items_and_warnings_sheets(tmp_path):
    path = tmp_path / "out.xlsx"
    to_excel(sample_result(), path)
    workbook = load_workbook(path)
    assert workbook.sheetnames == ["Items", "Warnings"]
    assert workbook["Items"].max_row == 3


def test_eval_score_counts_matches():
    spec = importlib.util.spec_from_file_location("evaluate", ROOT / "eval" / "evaluate.py")
    evaluate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(evaluate)

    gold = json.loads((ROOT / "eval" / "gold" / "service_agreement.json").read_text(encoding="utf-8"))
    predicted = [
        {"type": "penalty", "quote": "the Supplier shall pay a penalty of 1,500 EUR per day of delay"},
        {"type": "obligation", "quote": "Something invented"},
    ]
    assert evaluate.score(predicted, gold["items"]) == (1, 2, 6)
