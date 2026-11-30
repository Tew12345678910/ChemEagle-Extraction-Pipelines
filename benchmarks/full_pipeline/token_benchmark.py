"""Estimate token changes in the reaction JSON block from saved hybrid outputs."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from main_pdf import reaction_context_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path, nargs="+")
    parser.add_argument("--encoding", default="o200k_base")
    args = parser.parse_args()
    import tiktoken

    tokenizer = tiktoken.get_encoding(args.encoding)
    report = {"encoding": args.encoding, "figures": len(args.outputs), "reactions": 0,
              "original_tokens": 0, "compact_tokens": 0}
    for path in args.outputs:
        rows = json.loads(path.read_text(encoding="utf-8"))["reactions"]
        original = reaction_context_json(rows)
        compact = reaction_context_json(rows, compact=True)
        if json.loads(original) != json.loads(compact):
            raise ValueError(f"Reaction evidence changed in {path}")
        report["reactions"] += len(rows)
        report["original_tokens"] += len(tokenizer.encode_ordinary(original))
        report["compact_tokens"] += len(tokenizer.encode_ordinary(compact))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
