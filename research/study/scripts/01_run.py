#!/usr/bin/env python3
"""Run the matched-budget audit simulation on the replay corpus.

Outputs (under ``data/results``):

    runs_verified.parquet   full decision grid, primary corpus
    runs_lite.parquet       full decision grid, replication corpus
    runs_sequential.parquet adaptive audits
    group_harm.csv          aggregate-vs-repository masking analysis
    run_meta.json           configuration actually used
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from harness_audit.policies import POLICIES  # noqa: E402
from harness_audit.runner import RunConfig, group_harm, run, sequential  # noqa: E402


def load_corpus(directory: Path):
    outcomes = pd.read_parquet(directory / "outcomes.parquet")
    pairs = pd.read_csv(directory / "pairs.csv")
    tasks = pd.read_csv(directory / "tasks.csv")
    return outcomes, pairs, tasks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=ROOT.parent / "data/corpus")
    parser.add_argument("--corpus-lite", type=Path, default=ROOT.parent / "data/corpus_lite")
    parser.add_argument("--out", type=Path, default=ROOT.parent / "data/results")
    parser.add_argument("--reps", type=int, default=20)
    parser.add_argument("--budgets", type=int, nargs="+", default=[5, 10, 25, 50, 100, 200, 300, 400])
    parser.add_argument("--usd-budgets", type=float, nargs="+", default=[10.0, 25.0, 50.0, 100.0, 200.0, 400.0])
    parser.add_argument("--margin", type=float, default=0.02)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    config = RunConfig(
        budgets=tuple(args.budgets),
        usd_budgets=tuple(args.usd_budgets),
        reps=args.reps,
        margin=args.margin,
    )
    started = time.time()
    policy_names = list(POLICIES)

    for name, directory in (("verified", args.corpus), ("lite", args.corpus_lite)):
        if not (directory / "pairs.csv").exists():
            print(f"skip {name}: {directory} has no corpus")
            continue
        outcomes, pairs, tasks = load_corpus(directory)
        print(f"[{name}] {len(pairs)} pairs, {len(tasks)} tasks, {outcomes.shape[1]} systems")
        frame = run(outcomes, pairs, tasks, config, policies=policy_names)
        frame.to_parquet(args.out / f"runs_{name}.parquet")
        print(f"[{name}] {len(frame):,} decisions in {time.time() - started:.1f}s")

        if name == "verified":
            frame_seq = sequential(
                outcomes,
                pairs,
                tasks,
                policies=policy_names,
                max_budget=max(args.budgets),
                margin=args.margin,
            )
            frame_seq.to_parquet(args.out / "runs_sequential.parquet")
            # Sensitivity check: a Bonferroni-style threshold for eighty looks
            # (two-sided alpha 0.05 / 80 gives z about 3.4).
            frame_seq_strict = sequential(
                outcomes,
                pairs,
                tasks,
                policies=policy_names,
                max_budget=max(args.budgets),
                margin=args.margin,
                z=3.4,
            )
            frame_seq_strict.to_parquet(args.out / "runs_sequential_strict.parquet")
            group_harm(outcomes, pairs, tasks, margin=args.margin).to_csv(
                args.out / "group_harm.csv", index=False
            )

    meta = {
        "reps": args.reps,
        "budgets": args.budgets,
        "usd_budgets": args.usd_budgets,
        "margin": args.margin,
        "policies": policy_names,
        "folds": config.folds,
        "seed": config.seed,
        "elapsed_s": time.time() - started,
    }
    (args.out / "run_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: v for k, v in meta.items() if k != "policies"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
