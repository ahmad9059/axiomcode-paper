#!/usr/bin/env python3
"""Build the replay corpus from a checkout of SWE-bench/experiments.

Usage:
    python scripts/00_build_corpus.py [--archive DIR] [--out DIR]

The archive defaults to ``data/raw/swe-bench-experiments`` and the derived
corpus to ``data/corpus``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from harness_audit.corpus import build_corpus  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ROOT.parent / "data/raw/swe-bench-experiments")
    parser.add_argument("--out", type=Path, default=ROOT.parent / "data/corpus")
    parser.add_argument("--split", default="verified")
    parser.add_argument(
        "--universe",
        type=Path,
        default=ROOT.parent / "data/raw/swebench-verified/test.parquet",
        help="official task metadata parquet for the split",
    )
    parser.add_argument(
        "--cost-source",
        type=Path,
        default=None,
        help="tasks.csv from a corpus that has real per-task costs",
    )
    args = parser.parse_args()

    paths = build_corpus(
        args.archive,
        args.out,
        split=args.split,
        universe_path=args.universe,
        cost_source=args.cost_source,
    )
    for name, path in paths.items():
        print(f"{name:12s} {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
