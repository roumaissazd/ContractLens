"""Read a contract (PDF, Word or plain text) into a list of pages."""

from __future__ import annotations

from pathlib import Path

SUPPORTED = {".pdf", ".docx", ".txt", ".md"}


def load_pages(path: str | Path) -> list[str]:
    """Return the text of each page. Word and text files count as one page."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError(f"Unsupported file type '{suffix}'. Supported: {sorted(SUPPORTED)}")
    if not path.is_file():
        raise FileNotFoundError(path)

    if suffix == ".pdf":
        import pdfplumber

        with pdfplumber.open(path) as pdf:
            return [page.extract_text() or "" for page in pdf.pages]

    if suffix == ".docx":
        import docx

        document = docx.Document(str(path))
        return ["\n".join(p.text for p in document.paragraphs)]

    return [path.read_text(encoding="utf-8")]
