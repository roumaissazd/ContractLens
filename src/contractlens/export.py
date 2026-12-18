"""Exports for the contract manager: JSON (machine) and Excel (human)."""

from __future__ import annotations

from pathlib import Path

from .models import ExtractionResult

COLUMNS = ["Type", "Party", "Summary", "Due date", "Time limit", "Amount", "Page", "Clause", "Verified", "Status", "Quote"]


def to_json(result: ExtractionResult, path: str | Path) -> None:
    Path(path).write_text(result.model_dump_json(indent=2), encoding="utf-8")


def to_excel(result: ExtractionResult, path: str | Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Items"
    sheet.append(COLUMNS)
    for cell in sheet[1]:
        cell.font = Font(bold=True)

    unverified = PatternFill("solid", start_color="FFF2CC")
    for item in sorted(result.items, key=lambda i: (i.due_date is None, i.due_date, i.page)):
        sheet.append([
            item.type.value, item.party, item.summary,
            item.due_date.isoformat() if item.due_date else "", item.time_limit or "", item.amount or "",
            item.page, item.clause_id, "yes" if item.verified else "NO", item.status, item.quote,
        ])
        if not item.verified:
            for cell in sheet[sheet.max_row]:
                cell.fill = unverified

    for column, width in zip("ABCDEFGHIJK", (12, 18, 50, 12, 22, 14, 6, 8, 9, 10, 80)):
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "A2"

    warnings = workbook.create_sheet("Warnings")
    warnings.append(["Clause", "Kind", "Detail"])
    for warning in result.warnings:
        warnings.append([warning.clause_id, warning.kind, warning.detail])

    workbook.save(path)
