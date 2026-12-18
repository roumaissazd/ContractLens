"""Command line: contractlens extract contract.pdf --provider ollama -o result.xlsx"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

from . import __version__
from .export import to_excel, to_json
from .extractor import extract_file
from .llm import PROVIDERS, LLMError, OpenAICompatibleLLM
from .prompts import DEFAULT_PROMPT, PROMPTS


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(prog="contractlens", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    extract = sub.add_parser("extract", help="Extract obligations and rights from a contract")
    extract.add_argument("file", type=Path, help="PDF, DOCX or TXT contract")
    extract.add_argument("--provider", choices=list(PROVIDERS), default="ollama",
                         help="ollama = 100%% local (default), groq = cloud")
    extract.add_argument("--model", help="Override the provider's default model")
    extract.add_argument("--prompt", choices=list(PROMPTS), default=DEFAULT_PROMPT,
                         help="Prompt version (default: %(default)s)")
    extract.add_argument("-o", "--output", type=Path,
                         help="Output file (.json or .xlsx). Default: <contract>.json")
    args = parser.parse_args(argv)

    output = args.output or args.file.with_suffix(".json")

    def progress(done: int, total: int) -> None:
        print(f"\r  clause {done}/{total}", end="", file=sys.stderr, flush=True)

    try:
        llm = OpenAICompatibleLLM(args.provider, args.model)
        print(f"Analysing {args.file.name} with {llm.name}", file=sys.stderr)
        result = extract_file(args.file, llm, progress, prompt=args.prompt)
    except (LLMError, httpx.TransportError, FileNotFoundError, ValueError) as error:
        print(f"\nError: {error}", file=sys.stderr)
        if isinstance(error, httpx.ConnectError) and args.provider == "ollama":
            print("Is Ollama running? Install it from https://ollama.com, or use --provider groq.",
                  file=sys.stderr)
        return 1
    print(file=sys.stderr)

    if output.suffix.lower() == ".xlsx":
        to_excel(result, output)
    else:
        to_json(result, output)

    print(f"{len(result.items)} items ({result.verified_ratio:.0%} verified), "
          f"{len(result.warnings)} warnings -> {output}")
    for warning in result.warnings:
        if warning.kind == "prompt_injection":
            print(f"  ! possible prompt injection in {warning.clause_id}: {warning.detail!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
