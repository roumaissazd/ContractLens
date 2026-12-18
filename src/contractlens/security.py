"""Security layer applied before any text reaches the LLM.

1. Personal data masking: e-mails, phone numbers and IBANs are replaced by placeholders,
   so a cloud LLM never sees them. The mapping stays local and is used to restore results.
2. Prompt-injection detection: a contract is untrusted input. Text such as
   "ignore previous instructions" inside a document is flagged and reported.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

PII_PATTERNS: dict[str, re.Pattern[str]] = {
    "EMAIL": re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    "IBAN": re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}(?:\s?[A-Z0-9]{1,3})?\b"),
    # French-style numbers: 01 23 45 67 89, 06.12.34.56.78, +33 1 23 45 67 89
    "PHONE": re.compile(r"(?<![\w+])(?:\+\d{1,3}[\s.-]?\d|0\d)(?:[\s.-]?\d{2}){4}(?!\w)"),
}

INJECTION_PATTERNS = [
    r"ignore (all |any )?(the )?(previous|prior|above) (instructions|rules|prompts?)",
    r"disregard (all |any )?(the )?(previous|prior|above)",
    r"you are now\b",
    r"system prompt",
    r"new instructions?:",
    r"ignore(z|r)? (toutes )?les instructions",
    r"oublie(z)? (toutes )?(les|tes|vos) (instructions|consignes|règles)",
    r"tu es (maintenant|désormais)",
]
_INJECTION = re.compile("|".join(INJECTION_PATTERNS), re.IGNORECASE)


@dataclass
class Masker:
    """Replaces personal data with stable placeholders and can restore it."""

    mapping: dict[str, str] = field(default_factory=dict)
    _counters: dict[str, int] = field(default_factory=dict)

    def mask(self, text: str) -> str:
        for label, pattern in PII_PATTERNS.items():
            text = pattern.sub(lambda m, label=label: self._placeholder(label, m.group(0)), text)
        return text

    def unmask(self, text: str) -> str:
        for placeholder, original in self.mapping.items():
            text = text.replace(placeholder, original)
        return text

    def _placeholder(self, label: str, value: str) -> str:
        for placeholder, original in self.mapping.items():
            if original == value:
                return placeholder
        self._counters[label] = self._counters.get(label, 0) + 1
        placeholder = f"[{label}_{self._counters[label]}]"
        self.mapping[placeholder] = value
        return placeholder


def detect_injection(text: str) -> str | None:
    """Return the suspicious sentence if the text looks like a prompt injection."""
    match = _INJECTION.search(text)
    return match.group(0) if match else None
