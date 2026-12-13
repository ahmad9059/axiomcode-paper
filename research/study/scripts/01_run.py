#!/usr/bin/env python3
"""Run the matched-budget audit replay on both corpora.

Outputs (under ``data/results``):

    runs_verified.parquet      fixed task and dollar budgets, both gates
    seq_verified.parquet       sequential audits, nominal and Bonferroni thresholds
    runs_lite.parquet          fixed budgets on the Lite replication corpus
    seq_lite.parquet           sequential audits on Lite
    group_harm.csv             aggregate-vs-repository masking analysis
    run_meta.json              configuration and package versions actually used
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
from importlib import metadata
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from harness_audit.runner import RunConfig, group_harm, run  # noqa: E402

DATA = ROOT.parent / "data"


def load_corpus(directory: Path):
    outcomes = pd.read_parquet(directory / "outcomes.parquet")
    pairs = pd.read_csv(directory / "pairs.csv")
    tasks = pd.read_csv(directory / "tasks.csv")
    return outcomes, pairs, tasks


def versions() -> dict[str, str]:
    out = {"python": platform.python_version()}
    for package in ("numpy", "pandas", "scipy", "pyarrow", "PyYAML"):
        try:
            out[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            out[package] = "missing"
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reps", type=int, default=20)
    parser.add_argument("--margin", type=float, default=0.02)
    args = parser.parse_args()
    out = DATA / "results"
    out.mkdir(parents=True, exist_ok=True)

    config = RunConfig(reps=args.reps, margin=args.margin)
    for name, directory in (("verified", DATA / "corpus"), ("lite", DATA / "corpus_lite")):
        outcomes, pairs, tasks = load_corpus(directory)
        fixed, seq = run(outcomes, pairs, tasks, config)
        fixed.to_parquet(out / f"runs_{name}.parquet")
        seq.to_parquet(out / f"seq_{name}.parquet")
        print(f"[{name}] {len(pairs)} pairs: {len(fixed):,} fixed rows, {len(seq):,} sequential rows")
        if name == "verified":
            group_harm(outcomes, pairs, tasks, margin=args.margin).to_csv(
                out / "group_harm.csv", index=False
            )

    meta = {
        "reps": config.reps,
        "budgets": list(config.budgets),
        "usd_budgets": list(config.usd_budgets),
        "margin": config.margin,
        "alpha": config.alpha,
        "sequential_batch": config.seq_batch,
        "sequential_cap": config.seq_cap,
        "policies": list(config.policies),
        "seed_scheme": "crc32(repr((pair_id, policy_name, rep)))",
        "versions": versions(),
    }
    (out / "run_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta["versions"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
