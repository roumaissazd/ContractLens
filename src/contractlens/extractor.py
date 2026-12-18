"""The extraction agent: load -> split into clauses -> secure -> ask the LLM -> validate -> verify.

Each step is a guard against a known LLM failure:
- invalid JSON or wrong fields  -> Pydantic validation, one retry with the error message
- the same sentence twice       -> items quoting the same sentence are merged into one
- hallucinated content          -> the quote must really exist in the clause ("verified")
- confidential data leaking     -> personal data masked before the call, restored after
- prompt injection in the file  -> detected, reported, and the clause is fenced as data
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Callable
from pathlib import Path

from pydantic import ValidationError

from .chunker import split_clauses
from .llm import LLM
from .loader import load_pages
from .models import Clause, ContractItem, ExtractionResult, LLMItems, Warning_
from .prompts import DEFAULT_PROMPT, system_prompt, user_prompt
from .security import Masker, detect_injection

ProgressCallback = Callable[[int, int], None]


# When two items quote the same sentence, the merged item keeps the most specific type.
TYPE_PRIORITY = {"penalty": 0, "right": 1, "obligation": 2, "deadline": 3}


def extract_file(
    path: str | Path,
    llm: LLM,
    progress: ProgressCallback | None = None,
    prompt: str = DEFAULT_PROMPT,
    merge: bool = True,
) -> ExtractionResult:
    clauses = split_clauses(load_pages(path))
    result = extract_clauses(clauses, llm, progress, prompt=prompt, merge=merge)
    result.source = Path(path).name
    return result


def extract_clauses(
    clauses: list[Clause],
    llm: LLM,
    progress: ProgressCallback | None = None,
    prompt: str = DEFAULT_PROMPT,
    merge: bool = True,
) -> ExtractionResult:
    """merge=False keeps every item that differs by type, to measure the baseline."""
    system = system_prompt(prompt)
    result = ExtractionResult(source="", model=llm.name, prompt=prompt)
    by_key: dict[tuple[str, ...], ContractItem] = {}

    for index, clause in enumerate(clauses, start=1):
        if progress:
            progress(index, len(clauses))

        suspicious = detect_injection(clause.text)
        if suspicious:
            result.warnings.append(
                Warning_(clause_id=clause.id, kind="prompt_injection", detail=suspicious)
            )

        masker = Masker()
        masked_text = masker.mask(clause.text)
        items = _ask(llm, system, clause, masked_text, result)

        for item in items:
            item = _restore(item, masker)
            item.clause_id, item.page = clause.id, clause.page
            item.verified = quote_in_text(item.quote, clause.text)
            if not item.verified:
                result.warnings.append(
                    Warning_(clause_id=clause.id, kind="unverified_quote", detail=item.quote[:120])
                )
            key = (_normalize(item.quote),) if merge else (item.type.value, _normalize(item.quote))
            if key in by_key:
                by_key[key] = merge_items(by_key[key], item)
            else:
                by_key[key] = item

    result.items = list(by_key.values())
    return result


def merge_items(kept: ContractItem, other: ContractItem) -> ContractItem:
    """Combine two items quoting the same sentence: most specific type, no information lost."""
    first, second = sorted((kept, other), key=lambda i: TYPE_PRIORITY[i.type.value])
    data = first.model_dump()
    for field in ("due_date", "time_limit", "amount"):
        if not data[field]:
            data[field] = getattr(second, field)
    return ContractItem.model_validate(data)


def _ask(
    llm: LLM, system: str, clause: Clause, masked_text: str, result: ExtractionResult
) -> list[ContractItem]:
    prompt = user_prompt(clause.heading, masked_text)
    for attempt in range(2):
        raw = llm.complete_json(system, prompt)
        try:
            return LLMItems.model_validate(json.loads(_strip_fences(raw))).items
        except (json.JSONDecodeError, ValidationError) as error:
            if attempt == 0:
                prompt += (
                    f"\n\nYour previous answer was invalid: {str(error)[:300]}\n"
                    "Answer again with valid JSON in the required shape only."
                )
            else:
                result.warnings.append(
                    Warning_(clause_id=clause.id, kind="invalid_json", detail=str(error)[:200])
                )
    return []


def _restore(item: ContractItem, masker: Masker) -> ContractItem:
    data = item.model_dump()
    for field in ("party", "summary", "quote", "amount", "time_limit"):
        if data[field]:
            data[field] = masker.unmask(data[field])
    return ContractItem.model_validate(data)


def _strip_fences(raw: str) -> str:
    raw = raw.strip()
    match = re.search(r"```(?:json)?\s*(.*?)```", raw, re.DOTALL)
    return match.group(1) if match else raw


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.replace("’", "'").replace("“", '"').replace("”", '"')
    text = re.sub(r"\s+", " ", text)
    return text.strip(" .;:\"'")


def quote_in_text(quote: str, text: str) -> bool:
    """True if the quote is really in the source text (ignoring case, spaces and quote marks)."""
    quote_n = _normalize(quote)
    return bool(quote_n) and quote_n in _normalize(text)
