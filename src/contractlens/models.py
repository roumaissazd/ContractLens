"""Data models: every item the agent extracts is validated against these schemas."""

from __future__ import annotations

from datetime import date
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class ItemType(str, Enum):
    OBLIGATION = "obligation"
    RIGHT = "right"
    PENALTY = "penalty"
    DEADLINE = "deadline"


class Clause(BaseModel):
    """A piece of the contract, with where it comes from."""

    id: str
    page: int
    heading: str = ""
    text: str


class ContractItem(BaseModel):
    """One obligation, right, penalty or deadline found in the contract."""

    type: ItemType
    party: str = Field(description="Who holds the obligation or the right")
    summary: str = Field(description="One-sentence plain-language description")
    quote: str = Field(description="Exact sentence copied from the contract")
    due_date: date | None = None
    time_limit: str | None = Field(default=None, description='Relative limit, e.g. "within 30 days"')
    amount: str | None = None
    # Filled by the pipeline, never by the LLM:
    clause_id: str = ""
    page: int = 0
    verified: bool = False
    status: str = "pending"  # pending | accepted | rejected (human review)

    @field_validator("party", "summary", "quote")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("must not be empty")
        return value.strip()


class LLMItems(BaseModel):
    """The exact JSON shape the LLM must return for one clause."""

    items: list[ContractItem] = Field(default_factory=list)


class Warning_(BaseModel):
    clause_id: str
    kind: str  # e.g. "prompt_injection", "invalid_json", "unverified_quote"
    detail: str


class ExtractionResult(BaseModel):
    source: str
    model: str
    prompt: str = ""
    items: list[ContractItem] = Field(default_factory=list)
    warnings: list[Warning_] = Field(default_factory=list)

    @property
    def verified_ratio(self) -> float:
        if not self.items:
            return 0.0
        return sum(i.verified for i in self.items) / len(self.items)
