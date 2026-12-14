#!/usr/bin/env python3
"""Post-review analyses. The fixed comparator uses its own single-look cutoffs."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from harness_audit.analysis import exact_random, exact_random_sequential, label_frame
from harness_audit.boundary import critical_values
from harness_audit.decision import z_for

DATA = ROOT.parent / "data"
RES = DATA / "results"


def fixed_match(pairs, target, price):
    grid = list(range(5, 401, 5))
    # Each k is a separate design with the whole error budget.
    limits = {k: critical_values(500, [k])[k] for k in grid}
    prob = exact_random(pairs[pairs.net <= -10], grid, fixed_bounds=limits)
    curve = prob.groupby("budget")[["reject", "accept", "hold"]].mean()
    curve.to_csv(RES / "boundary_fixed.csv")
    k = int(curve[curve.reject >= target].index.min())
    return dict(tasks=k, cost=2*k*price, detection=float(curve.loc[k, "reject"]),
                fa=float(curve.loc[k, "accept"]), cutoffs=limits)


def classes(frame):
    result = {}
    for label in ["all", "harmful", "useful", "neutral"]:
        part = frame if label == "all" else frame[frame.label == label]
        result[label] = dict(n=len(part), tasks=float(part.n_tasks.mean()),
                             completed_tasks=float((part.n_tasks + 100*part.hold).mean()),
                             cost=float(part.cost_usd.mean()),
                             completed_cost=float(part.completion_cost.mean()),
                             reject=float(part.reject.mean()), accept=float(part.accept.mean()),
                             hold=float(part.hold.mean()))
    return result


def finite_checks(pairs, outcomes, costs, bounds):
    def evaluate(p):
        return exact_random_sequential(outcomes, p, costs, list(bounds), None,
                                       cutoffs=bounds).merge(label_frame(p), on="pair_id")

    primary = evaluate(pairs)
    tied = pairs.base_id.str[:8] == pairs.cand_id.str[:8]
    reverse = pairs[tied].copy()
    reverse["base_id"], reverse["cand_id"] = pairs.loc[tied, "cand_id"], pairs.loc[tied, "base_id"]
    reverse["net"] = -reverse.net
    reverse["delta_lo"], reverse["delta_hi"] = -pairs.loc[tied, "delta_hi"], -pairs.loc[tied, "delta_lo"]
    untied = primary[~primary.pair_id.isin(reverse.pair_id)]
    flipped = pd.concat([untied, evaluate(reverse)], ignore_index=True)
    result = dict(primary=classes(primary), drop=classes(untied), reverse=classes(flipped),
                  tied_nets=sorted(int(x) for x in pairs[tied].net))
    result["worst_accept"] = float(primary[primary.label == "harmful"].accept.max())
    result["worst_reject"] = float(primary[primary.label != "harmful"].reject.max())
    return result


def flip_curve(bounds):
    rows = []
    case = pd.DataFrame([dict(pair_id="synthetic", base_id="a", cand_id="b")])
    for rate in (2, 4, 6, 10, 20):
        g = (5*rate-10)//2
        l = g+10
        y = pd.DataFrame(dict(a=[1]*l+[0]*(500-l), b=[0]*l+[1]*g+[0]*(500-l-g)))
        row = dict(flip_pct=rate, gains=g, losses=l)
        for name, cuts in (("wald", None), ("boundary", bounds)):
            seq = exact_random_sequential(y, case, np.ones(500), list(bounds),
                                          z_for(looks=8), cutoffs=cuts)
            row[name] = float(seq.accept.iloc[0])
        rows.append(row)
    return rows


def main():
    facts = json.loads((RES / "facts.json").read_text())
    bounds = {int(k): v for k, v in facts["boundary_cutoffs"].items()}
    pairs = pd.read_csv(DATA / "corpus/pairs.csv")
    outcomes = pd.read_parquet(DATA / "corpus/outcomes.parquet")
    tasks = pd.read_csv(DATA / "corpus/tasks.csv").set_index("instance_id")
    costs = tasks.loc[outcomes.index, "cost_median_usd"].to_numpy()
    result = finite_checks(pairs, outcomes, costs, bounds)
    result["flip_curve"] = flip_curve(bounds)
    print(json.dumps(result, indent=2), flush=True)
    result["fixed"] = fixed_match(pairs, result["primary"]["harmful"]["reject"], costs.mean())
    print("matched", {k:v for k,v in result["fixed"].items() if k != "cutoffs"})
    (RES / "gate.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
