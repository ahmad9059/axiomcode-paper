"""Cross-check the published evidence against both stored replay grids."""
import json
from pathlib import Path

import numpy as np
import pandas as pd


DATA = Path(__file__).resolve().parents[2] / "data"
RES = DATA / "results"


def validate_grid(split, folder, meta):
    pairs = pd.read_csv(DATA / folder / "pairs.csv")
    tasks = pd.read_csv(DATA / folder / "tasks.csv")
    runs = pd.read_parquet(RES / f"runs_{split}.parquet")
    seq = pd.read_parquet(RES / f"seq_{split}.parquet")
    count = len(pairs) * len(meta["policies"]) * meta["reps"]
    budgets = [k for k in meta["budgets"] if k <= len(tasks)]
    assert len(runs) == 2 * count * (len(budgets) + len(meta["usd_budgets"]))
    assert len(seq) == 3 * count
    keys = ["pair_id", "policy", "rep"]
    assert not runs.duplicated(keys + ["rule", "budget_unit", "budget"]).any()
    assert not seq.duplicated(keys + ["threshold"]).any()
    dollars = runs[runs.budget_unit == "usd"]
    assert (dollars.cost_usd <= dollars.budget + 1e-10).all()
    fixed = runs[runs.budget_unit == "tasks"]
    assert (fixed.n_tasks == fixed.budget).all()
    full = runs[runs.n_tasks == len(tasks)]
    assert len(full) >= 2 * count
    assert full.covers.all() and (full.gain - full.loss == full.net).all()
    assert (full.decision == np.where(full.net*50 <= -len(tasks), "reject", "accept")).all()
    assert np.allclose(full.cost_usd, 2 * tasks.cost_median_usd.sum())
    cap = min(meta["sequential_cap"], int(0.8 * len(tasks)))
    step = np.where(seq.threshold == "bonferroni50", 50, meta["sequential_batch"])
    assert (seq.n_tasks % step == 0).all()
    assert (seq.stopped_early == (seq.n_tasks < cap // step * step)).all()
    assert not ((seq.decision == "inconclusive") & seq.stopped_early).any()
    print(f"{split}: {len(runs):,} fixed, {len(seq):,} sequential, "
          f"{len(full):,} census checks passed")


def main():
    if not __debug__:
        raise RuntimeError("validation requires assertions enabled")
    facts = json.loads((RES / "facts.json").read_text())
    for split, folder in (("verified", "corpus"), ("lite", "corpus_lite")):
        validate_grid(split, folder, facts["run_meta"])
    pairs = pd.read_csv(DATA / "corpus/pairs.csv")
    seq = pd.read_csv(RES / "exact_sequential.csv")
    assert not seq.duplicated(["pair_id", "threshold"]).any()
    assert len(seq) == 6 * len(pairs)
    assert np.allclose(seq.reject + seq.accept + seq.hold, 1, atol=1e-10, rtol=0)
    bound = seq[seq.threshold == "boundary"].merge(pairs, on="pair_id")
    harm = bound[bound.net <= -10]
    gate = json.loads((RES / "gate.json").read_text())
    curve = pd.read_csv(RES / "boundary_fixed.csv")
    assert list(curve.budget) == list(range(5, 401, 5))
    assert np.allclose(curve.reject + curve.accept + curve.hold, 1)
    assert curve[curve.reject >= harm.reject.mean()].budget.min() == gate["fixed"]["tasks"]
    for k in (200, 400):
        fixed = seq[seq.threshold == f"boundary{k}"]
        assert np.isclose(fixed[fixed.pair_id.isin(harm.pair_id)].reject.mean(),
                          curve.loc[curve.budget == k, "reject"].iloc[0])
    assert gate["reverse"]["harmful"]["n"] == len(harm) + len(gate["tied_nets"])
    assert np.isclose(gate["primary"]["all"]["tasks"], bound.n_tasks_x.mean())
    tails = pd.read_csv(RES / "calibration_tails.csv")
    assert len(tails) == 32 and not tails.duplicated(["ordering", "look", "tail"]).any()
    for r in tails.itertuples():
        assert int(r.numerator)*320 <= int(r.denominator)
        assert r.gains-r.losses == (-10 if r.tail == "accept" else -9)
    paths = pd.read_csv(RES / "calibration_pairs.csv")
    assert len(paths) == 2*len(pairs) and not paths.duplicated(["pair_id", "ordering"]).any()
    original = paths[paths.ordering == "boundary"].set_index("pair_id")
    fields = ["accept", "reject", "hold", "n_tasks", "cost_usd", "completion_cost"]
    assert np.allclose(original[fields], seq[seq.threshold == "boundary"].set_index(
        "pair_id").loc[original.index, fields], rtol=0, atol=1e-10)
    assert paths.error.max() <= .025 and (paths.completed_tasks <= 500+1e-9).all()
    iid = pd.read_csv(RES / "iid_pairs.csv").merge(pairs, on="pair_id", validate="1:1")
    assert len(iid) == len(pairs) and iid.tasks.between(50-1e-8, 400+1e-8).all()
    assert np.allclose(iid.reject + iid.accept + iid.hold, 1, atol=1e-10, rtol=0)
    assert iid[iid.net <= -10].accept.max() <= .025 and iid[iid.net > -10].reject.max() <= .025
    assert len(harm) == facts["corpus"]["n_harmful"]
    assert harm.accept.max() <= 0.025 and bound[bound.net > -10].reject.max() <= 0.025
    assert np.isclose(1-harm.accept.mean(), facts["completion"]["detect"])
    assert np.isclose(bound.completion_cost.mean(), facts["completion"]["cost"])
    assert (seq.completion_cost >= seq.cost_usd - 1e-9).all()
    assert (seq.completion_cost <= facts["corpus"]["full_suite_cost_usd"] + 1e-9).all()
    alt = json.loads((RES / "alternatives.json").read_text())
    for rule in ("score_r", "wald"):
        for side in ("accept", "reject"):
            assert alt[rule][side]["union_worst"] <= alt[rule][side]["worst"] <= 0.025
    for rule in alt["rules"].values():
        assert all(np.isclose(c["reject"] + c["accept"] + c["hold"], 1) for c in rule.values())
    print(f"boundary: {100*harm.reject.mean():.2f}% detect, {100*harm.accept.mean():.2f}% "
          f"false acceptance, {bound.n_tasks_x.mean():.2f} tasks; "
          f"with completion: {100*(1-harm.accept.mean()):.2f}% detect, "
          f"${bound.completion_cost.mean():.2f} mean cost")


if __name__ == "__main__":
    main()
