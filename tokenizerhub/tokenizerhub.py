"""File-based CLI for the existing TokenizerHub counter."""

from __future__ import annotations

import argparse
import json
import sys
from contextlib import redirect_stdout
from dataclasses import asdict
from pathlib import Path

from src.counter import TokenizerCounter
from src.registry import MODELS, TOKENIZERS, count_metadata


ROOT = Path(__file__).resolve().parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Count UTF-8 text with TokenizerHub")
    parser.add_argument("--file", type=Path, help="UTF-8 input file (whitespace preserved)")
    parser.add_argument("--tokenizer", default="all", choices=["all", "list", *TOKENIZERS])
    parser.add_argument("--format", choices=["json"], default="json")
    parser.add_argument("--offline", action="store_true", help="Use existing local tokenizer caches only")
    args = parser.parse_args(argv)

    if args.tokenizer == "list":
        payload = {"tokenizers": [{**asdict(spec), **count_metadata(spec)} for spec in TOKENIZERS.values()]}
        print(json.dumps(payload, ensure_ascii=True))
        return 0
    if args.file is None:
        parser.error("--file is required unless --tokenizer list is used")

    try:
        # newline="" disables Python's universal-newline translation, including CRLF.
        with args.file.open("r", encoding="utf-8", newline="") as source:
            text = source.read()
        selected = list(TOKENIZERS) if args.tokenizer == "all" else [args.tokenizer]
        # Keep dependency messages and future counter logging out of machine output.
        with redirect_stdout(sys.stderr):
            counter = TokenizerCounter(ROOT, allow_download=False)
            results = []
            for tokenizer_id in selected:
                model = next(model for model in MODELS if model.tokenizer_id == tokenizer_id)
                result = counter.count_model(text, model)
                results.append(asdict(result))
                if result.error:
                    print(result.error, file=sys.stderr)
    except (OSError, UnicodeError) as exc:
        print(f"TokenizerHub: {exc}", file=sys.stderr)
        return 1

    print(json.dumps({"text_length": len(text), "results": results}, ensure_ascii=True))
    return 1 if any(result["status"] == "error" for result in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
