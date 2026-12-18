"""Measure extraction quality against hand-annotated contracts.

Gold file format (eval/gold/<name>.json):
    {"contract": "samples/service_agreement.txt",
     "items": [{"type": "obligation", "quote": "The Supplier shall deliver ..."}, ...]}

A predicted item matches a gold item when the types are equal and one quote contains the
other (after normalisation). We report precision, recall and F1, so prompt versions and
models can be compared with numbers instead of impressions.

Usage:
    python eval/evaluate.py --provider ollama
    python eval/evaluate.py --provider groq --model openai/gpt-oss-20b

Next step (roadmap): convert the public CUAD dataset (510 contracts annotated by lawyers,
CC BY 4.0) into this gold format to evaluate on real contracts.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from contractlens.extractor import _normalize, extract_file
from contractlens.llm import PROVIDERS, OpenAICompatibleLLM
from contractlens.prompts import DEFAULT_PROMPT, PROMPTS

ROOT = Path(__file__).resolve().parent.parent


def score(predicted: list[dict], gold: list[dict]) -> tuple[int, int, int]:
    """Return (true positives, number predicted, number gold)."""
    used: set[int] = set()
    hits = 0
    for p in predicted:
        pq = _normalize(p["quote"])
        for g_index, g in enumerate(gold):
            if g_index in used or g["type"] != p["type"]:
                continue
            gq = _normalize(g["quote"])
            if pq and gq and (pq in gq or gq in pq):
                used.add(g_index)
                hits += 1
                break
    return hits, len(predicted), len(gold)


def print_errors(predicted: list[dict], gold: list[dict]) -> None:
    """Show what was predicted but not annotated, and what was annotated but missed."""
    for p in predicted:
        if score([p], gold)[0] == 0:
            print(f"   + extra   [{p['type']}] {p['quote'][:90]}")
    for g in gold:
        if score(predicted, [g])[0] == 0:
            print(f"   - missed  [{g['type']}] {g['quote'][:90]}")


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=list(PROVIDERS), default="ollama")
    parser.add_argument("--model")
    parser.add_argument("--prompt", choices=list(PROMPTS), default=DEFAULT_PROMPT)
    parser.add_argument("-v", "--verbose", action="store_true", help="List extra and missed items")
    parser.add_argument("--no-merge", action="store_true",
                        help="Keep items that quote the same sentence with different types (baseline)")
    parser.add_argument("--gold", type=Path, default=ROOT / "eval" / "gold")
    args = parser.parse_args()

    llm = OpenAICompatibleLLM(args.provider, args.model)
    total_hits = total_pred = total_gold = 0
    for gold_file in sorted(args.gold.glob("*.json")):
        gold = json.loads(gold_file.read_text(encoding="utf-8"))
        result = extract_file(ROOT / gold["contract"], llm, prompt=args.prompt, merge=not args.no_merge)
        predicted = [{"type": i.type.value, "quote": i.quote} for i in result.items]
        hits, n_pred, n_gold = score(predicted, gold["items"])
        total_hits, total_pred, total_gold = total_hits + hits, total_pred + n_pred, total_gold + n_gold
        print(f"{gold_file.stem}: {hits}/{n_gold} found, {n_pred} predicted")
        if args.verbose:
            print_errors(predicted, gold["items"])

    precision = total_hits / total_pred if total_pred else 0.0
    recall = total_hits / total_gold if total_gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    merge = "no merge" if args.no_merge else "merge"
    print(f"\nprompt {args.prompt} ({merge}) | {llm.name}")
    print(f"precision {precision:.2f} | recall {recall:.2f} | F1 {f1:.2f}")


if __name__ == "__main__":
    main()
