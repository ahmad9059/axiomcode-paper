#!/usr/bin/env python3
"""Build the replay corpora from a checkout of SWE-bench/experiments.

Usage:
    python scripts/00_build_corpus.py

Expects (see README for download commands):
    data/raw/swe-bench-experiments/          archive checkout at the pinned commit
    data/raw/swebench-verified/test.parquet  official Verified task metadata
    data/raw/swebench-lite/test.parquet      official Lite task metadata

Writes ``data/corpus`` (Verified) and ``data/corpus_lite`` (Lite). Lite borrows
Verified per-task costs by instance id, because only Verified runs report cost.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from harness_audit.corpus import build_corpus  # noqa: E402

DATA = ROOT.parent / "data"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=DATA / "raw/swe-bench-experiments")
    parser.add_argument("--margin", type=float, default=0.02)
    args = parser.parse_args()

    verified = build_corpus(
        args.archive,
        DATA / "corpus",
        split="verified",
        universe_path=DATA / "raw/swebench-verified/test.parquet",
        margin=args.margin,
    )
    lite = build_corpus(
        args.archive,
        DATA / "corpus_lite",
        split="lite",
        universe_path=DATA / "raw/swebench-lite/test.parquet",
        cost_source=verified["tasks"],
        margin=args.margin,
    )
    for name, paths in (("verified", verified), ("lite", lite)):
        flow = json.loads(paths["provenance"].read_text())["selection_flow"]
        print(name, json.dumps(flow))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
