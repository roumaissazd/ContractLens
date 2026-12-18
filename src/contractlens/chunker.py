"""Split contract pages into clauses, keeping the page number of each one.

Contracts are numbered ("Article 3", "3.2", "Section 4", "ARTICLE IV"...). We cut on those
headings so that the LLM sees one coherent clause at a time and every extracted item can
point back to its clause and page.
"""

from __future__ import annotations

import re

from .models import Clause

HEADING = re.compile(
    r"""^\s*(
        (article|section|clause)\s+[\dIVXLC]+[\.\d]*\b.*      # Article 3 / Section 4.1 / ARTICLE IV
        | \d{1,2}(\.\d{1,2})*\.?\s+[A-ZÀ-Ý][^\n]{0,80}        # 3. Payment / 3.2 Delivery
    )$""",
    re.IGNORECASE | re.VERBOSE,
)

MAX_CHARS = 4000  # keep each prompt small; long clauses are split on paragraphs


def split_clauses(pages: list[str], max_chars: int = MAX_CHARS) -> list[Clause]:
    clauses: list[Clause] = []
    heading, buffer, start_page = "Preamble", [], 1

    def flush() -> None:
        text = "\n".join(buffer).strip()
        if text:
            for part in _split_long(text, max_chars):
                clauses.append(
                    Clause(id=f"c{len(clauses) + 1}", page=start_page, heading=heading, text=part)
                )

    for page_number, page in enumerate(pages, start=1):
        for line in page.splitlines():
            if HEADING.match(line):
                flush()
                heading, buffer, start_page = line.strip(), [], page_number
            else:
                if not buffer:
                    start_page = page_number
                buffer.append(line)
    flush()
    return clauses


def _split_long(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    parts, current = [], ""
    for paragraph in re.split(r"\n\s*\n", text):
        if current and len(current) + len(paragraph) > max_chars:
            parts.append(current.strip())
            current = ""
        current += paragraph + "\n\n"
    if current.strip():
        parts.append(current.strip())
    return parts
