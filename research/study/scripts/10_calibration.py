"""Controlled ordering comparison: same suite, looks, error and stopping rules."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from harness_audit.analysis import exact_random_sequential, label_frame
from harness_audit.boundary import critical_values, wald_ranks

DATA = ROOT.parent / "data"
RES = DATA / "results"


def main():
    pairs = pd.read_csv(DATA / "corpus/pairs.csv")
    outcomes = pd.read_parquet(DATA / "corpus/outcomes.parquet")
    prices = pd.read_csv(DATA / "corpus/tasks.csv").set_index("instance_id")
    costs = prices.loc[outcomes.index, "cost_median_usd"].to_numpy()
    looks = list(range(50, 401, 50))
    grids = {k: wald_ranks(k) for k in looks}
    rows, tails = [], []
    for name, ranks in (("boundary", None), ("exact_wald", grids)):
        evidence = []
        cuts = critical_values(500, looks, rank_grids=ranks, witnesses=evidence)
        tails.extend(dict(ordering=name, **r) for r in evidence)
        paths = exact_random_sequential(outcomes, pairs, costs, looks, None,
                                        cutoffs=cuts, rank_grids=ranks)
        rows.append(paths.merge(label_frame(pairs), on="pair_id").assign(ordering=name))
    pd.DataFrame(tails).to_csv(RES / "calibration_tails.csv", index=False)
    paths = pd.concat(rows, ignore_index=True)
    paths["completed_tasks"] = paths.n_tasks + 100*paths.hold
    paths["error"] = np.where(paths.label == "harmful", paths.accept, paths.reject)
    assert np.allclose(paths.reject + paths.accept + paths.hold, 1, rtol=0, atol=1e-10)
    assert paths.error.max() <= .025
    paths.to_csv(RES / "calibration_pairs.csv", index=False)
    summary = {}
    for name, frame in paths.groupby("ordering"):
        summary[name] = {}
        for label in ("all", "harmful", "neutral", "useful"):
            group = frame if label == "all" else frame[frame.label == label]
            metrics = group[["reject", "accept", "hold", "n_tasks", "completed_tasks",
                             "cost_usd", "completion_cost", "error"]].mean().to_dict()
            metrics.update(n=len(group), worst_error=float(group.error.max()),
                           completed_correct=1-metrics["error"])
            summary[name][label] = metrics
            print(name, label, {k: round(v, 6) for k, v in metrics.items()})
    (RES / "calibration.json").write_text(json.dumps(summary, indent=2)+"\n")


if __name__ == "__main__":
    main()
