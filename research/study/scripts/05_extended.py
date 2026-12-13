#!/usr/bin/env python3
"""Robustness analyses and hypothesis verdicts.

* margin sweep: re-decide the stored samples at margins from 1 to 5 pp;
* per-model-group detection, to show whether one group drives the result;
* sensitivity transfer between model-group-disjoint halves of the corpus
  (groups are system-disjoint, so no system appears on both sides);
* verdicts for the study hypotheses, computed from the data with the criteria
  written in ``notes/pre-registration.md``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from harness_audit.analysis import exact_random, label_frame  # noqa: E402
from harness_audit.decision import decide_arrays, half_width, z_for  # noqa: E402
from harness_audit.policies import POLICIES as selectors, compute_features  # noqa: E402
from harness_audit.runner import development_pairs, _stable_seed  # noqa: E402

DATA = ROOT.parent / "data"
RES = DATA / "results"
POLICIES = ["random", "stratified", "cheapest", "priciest", "hardest",
            "informative", "delta_corr", "strat_inf", "cost_weighted"]


def margin_sweep(runs: pd.DataFrame, pairs: pd.DataFrame) -> pd.DataFrame:
    budgets = [25, 50, 100, 200, 400]
    sub = runs[(runs.rule == "ci") & (runs.budget_unit == "tasks") & (runs.policy != "random")
               & runs.budget.isin(budgets)].copy()
    net = (sub.gain - sub.loss).to_numpy()
    rows = []
    for margin in (0.01, 0.02, 0.03, 0.05):
        labels = label_frame(pairs, margin)[["pair_id", "label"]]
        decision = decide_arrays(net, sub.n_tasks.to_numpy(), sub.half_width.to_numpy(), margin, "ci")
        frame = sub[["pair_id", "policy", "budget"]].copy()
        frame["reject"] = (decision == "reject").astype(float)
        # Random sampling is exact at every margin, as in the main tables.
        exact = exact_random(pairs, budgets, margin)
        exact = exact[exact.rule == "ci"][["pair_id", "policy", "budget", "reject"]]
        frame = pd.concat([frame.astype({"policy": str}), exact], ignore_index=True)
        frame = frame.merge(labels, on="pair_id")
        harmful = frame[frame.label == "harmful"]
        agg = harmful.groupby(["policy", "budget"], observed=True).reject.mean().reset_index()
        agg["margin"] = margin
        agg["n_harmful"] = int(labels.label.eq("harmful").sum())
        rows.append(agg)
    return pd.concat(rows, ignore_index=True).rename(columns={"reject": "detect"})


def per_model(pp: pd.DataFrame) -> pd.DataFrame:
    sub = pp[(pp.rule == "ci") & (pp.budget_unit == "tasks") & (pp.label == "harmful")
             & pp.policy.isin(["random", "delta_corr"]) & pp.budget.isin([50, 200])]
    out = sub.groupby(["model", "policy", "budget"], observed=True).agg(
        detect=("reject", "mean"), n=("pair_id", "nunique")).reset_index()
    return out


def transfer(pairs: pd.DataFrame, outcomes: pd.DataFrame, tasks: pd.DataFrame,
             draws: int = 200, seed: int = 20261210) -> pd.DataFrame:
    """Spearman correlation of task sensitivity between group-disjoint halves."""
    rng = np.random.default_rng(seed)
    groups = pairs.model.unique()
    rows = []
    for d in range(draws):
        side = rng.random(len(groups)) < 0.5
        if side.all() or (~side).all():
            continue
        left = pairs[pairs.model.isin(groups[side])]
        right = pairs[pairs.model.isin(groups[~side])]
        a = compute_features(outcomes, left, tasks).sensitivity
        b = compute_features(outcomes, right, tasks).sensitivity
        rho, _ = stats.spearmanr(a, b)
        rows.append({"draw": d, "rho": rho, "n_left": len(left), "n_right": len(right)})
    biggest = pairs.model.value_counts().index[0]
    a = compute_features(outcomes, pairs[pairs.model == biggest], tasks).sensitivity
    b = compute_features(outcomes, pairs[pairs.model != biggest], tasks).sensitivity
    rho, _ = stats.spearmanr(a, b)
    rows.append({"draw": -1, "rho": rho, "n_left": int((pairs.model == biggest).sum()),
                 "n_right": int((pairs.model != biggest).sum())})
    return pd.DataFrame(rows)


def verdicts(facts: dict) -> list[dict]:
    T = facts["tasks"]["ci"]
    P = facts["tasks"]["point"]
    budgets = [str(b) for b in facts["budgets"]]

    drops = {}
    for p in POLICIES:
        series = [T["detect"][p][b] for b in budgets]
        drops[p] = max(0.0, max(series[i] - series[i + 1] for i in range(len(series) - 1)))
    monotone = sum(1 for d in drops.values() if d <= 1e-9)
    worst = max(drops.values())

    def contrasts(policy: str, family: str = "contrasts_correct") -> list[dict]:
        return [c for c in facts[family] if c["a"] == policy]

    # H2 keeps its stated outcome, correct verdicts over all model groups. The
    # detection contrasts cover only the 8 groups with harmful comparisons; their
    # smallest attainable p (2/256) cannot survive Holm over 24 contrasts, so
    # they are reported as description. Direction is read from the group-level
    # difference, the statistic that is tested.
    sens = contrasts("informative")
    sens_sig = [c for c in sens if c["p_holm"] < 0.05 and c["group_diff"] > 0]
    sens_dir = all(c["group_diff"] > 0 for c in sens)

    cheap = contrasts("cheapest")
    cheap_sig = [c for c in cheap if c["p_holm"] < 0.05 and c["group_diff"] < 0]
    cheap_dir = all(c["group_diff"] < 0 for c in cheap)

    point_fa = [P["false_accept"]["random"][b] for b in ("25", "50", "100", "200")]
    ci_fa = [T["false_accept"]["random"][b] for b in ("25", "50", "100", "200")]
    h3 = all(p > c for p, c in zip(point_fa, ci_fa))

    three = next(r for r in facts["power"] if abs(r["decline"] - 0.03) < 1e-9)
    n_tasks = facts["corpus"]["n_tasks"]
    h4 = three["median_tasks"] > n_tasks / 2

    def diffs(rows: list[dict]) -> str:
        values = "/".join(f"{int(round(c['group_diff'] * 100)):+d}" for c in rows)
        return f"{values} pp; min Holm p {min(c['p_holm'] for c in rows):.2f}"

    return [
        {"id": "H1", "claim": "Detection rises with budget",
         "result": "supported" if monotone == len(POLICIES) else "partly supported",
         "evidence": f"{monotone}/{len(POLICIES)} policies monotone"
                     + ("" if worst <= 1e-9 else f"; largest drop {worst*100:.0f} pp")},
        {"id": "H2", "claim": "Sensitivity ranking beats random",
         "result": "supported" if sens_sig else ("not established" if sens_dir else "not supported"),
         "evidence": diffs(sens)},
        {"id": "H3", "claim": "Point gate accepts more harmful changes",
         "result": "supported" if h3 else "not supported",
         "evidence": "/".join(f"{p*100:.0f}" for p in point_fa) + "% vs "
                     + "/".join(f"{c*100:.0f}" for c in ci_fa) + "%"},
        {"id": "H4", "claim": "Declines near the margin need most of the suite",
         "result": "supported" if h4 else "not supported",
         "evidence": f"{three['median_tasks']:.0f} of {n_tasks} tasks for 3 pp"},
        {"id": "H5", "claim": "Cheapest-first is worse than random",
         "result": "supported" if cheap_sig else ("direction only" if cheap_dir else "not supported"),
         "evidence": diffs(cheap)},
    ]


def stress_checks(pairs, outcomes, tasks, pp):
    """Post hoc checks of timing, model overlap and comparison composition."""
    base = pp[(pp.rule == "ci") & (pp.budget_unit == "tasks") & (pp.budget == 50)]
    biggest = pairs.model.value_counts().index[0]
    random = base[base.policy == "random"]
    checks = {}
    for name, subset in (
        ("outside_largest", pairs[pairs.model != biggest]),
        ("strictly_beyond", pairs[pairs.net < -10]),
        ("at_margin", pairs[pairs.net == -10]),
        ("different_dates", pairs[pairs.base_id.str[:8] != pairs.cand_id.str[:8]]),
    ):
        h = base[(base.label == "harmful") & base.pair_id.isin(subset.pair_id)]
        checks[name] = {"n": int(h.pair_id.nunique()),
                        "detection": h.groupby("policy", observed=True).reject.mean().to_dict()}

    rows = []
    for r in pairs.itertuples():
        dev = development_pairs(pairs, r.base_id, r.cand_id)
        diff = (outcomes[r.cand_id] - outcomes[r.base_id]).to_numpy()
        for mode, train in (
            ("earlier", dev[dev.cand_id.str[:8] < r.cand_id[:8]]),
            ("outside_model", dev[dev.model != r.model]),
        ):
            if train.empty:
                continue
            features = compute_features(outcomes, train, tasks)
            for policy in ("informative", "delta_corr"):
                samples = []
                for rep in range(100):
                    rng = np.random.default_rng(_stable_seed(r.pair_id, policy, rep))
                    samples.append(diff[selectors[policy].order(features, rng)[:50]])
                x = np.asarray(samples)
                g, l = (x == 1).sum(axis=1), (x == -1).sum(axis=1)
                hw = half_width(g, l, 50, len(tasks), z_for())
                dec = decide_arrays(g-l, np.full(len(g), 50), hw, 0.02, "ci")
                rows.append(dict(pair_id=r.pair_id, mode=mode, policy=policy,
                                 train=len(train), harmful=r.harmful,
                                 reject=float((dec == "reject").mean()),
                                 coverage=float((np.abs((g-l)/50-r.delta_true) <= hw).mean())))
    detail = pd.DataFrame(rows)
    detail.to_csv(RES / "transfer_replay.csv", index=False)
    for mode, sub in detail.groupby("mode"):
        harmful = sub[sub.harmful]
        matched = random[random.pair_id.isin(harmful.pair_id)]
        checks[mode] = dict(n=int(sub.pair_id.nunique()), harmful=int(len(matched)),
                            random=float(matched.reject.mean()),
                            detection=harmful.groupby("policy").reject.mean().to_dict(),
                            coverage=sub.groupby("policy").coverage.mean().to_dict())
    return checks


def power_check(facts):
    """Hold net loss fixed while varying discordance on feasible populations."""
    rows = []
    for r in facts["power"]:
        if r["decline"] not in (0.03, 0.05, 0.10, 0.15):
            continue
        net_loss = round(500 * r["decline"])
        k = round(r["median_tasks"])
        # Keep parity with net loss; the centre is approximately 20% flips.
        cases = pd.DataFrame([
            dict(pair_id=name, n_gain=g, n_loss=g + net_loss, n_tasks=500, net=-net_loss)
            for name, g in (("one_way", 0), ("typical", (100-net_loss)//2),
                            ("high", (200-net_loss)//2))
        ])
        result = exact_random(cases, [k])
        for cell in result[result.rule == "ci"].merge(cases, on="pair_id").itertuples():
            rows.append(dict(decline=r["decline"], tasks=k, scenario=cell.pair_id,
                             gains=cell.n_gain, losses=cell.n_loss, detection=cell.reject))
    return rows


def main() -> int:
    pairs = pd.read_csv(DATA / "corpus/pairs.csv")
    tasks = pd.read_csv(DATA / "corpus/tasks.csv")
    outcomes = pd.read_parquet(DATA / "corpus/outcomes.parquet")
    runs = pd.read_parquet(RES / "runs_verified.parquet")
    pp = pd.read_parquet(RES / "per_pair_verified.parquet")
    facts = json.loads((RES / "facts.json").read_text())

    sweep = margin_sweep(runs, pairs)
    sweep.to_csv(RES / "margin_sweep.csv", index=False)
    models = per_model(pp)
    models.to_csv(RES / "per_model.csv", index=False)
    trans = transfer(pairs, outcomes, tasks)
    trans.to_csv(RES / "transfer.csv", index=False)
    random_draws = trans[trans.draw >= 0]

    extended = {
        "power_check": power_check(facts),
        "stress": stress_checks(pairs, outcomes, tasks, pp),
        "margin_sweep": sweep.round(6).to_dict(orient="records"),
        "per_model": models.round(6).to_dict(orient="records"),
        "transfer_mean": float(random_draws.rho.mean()),
        "transfer_min": float(random_draws.rho.min()),
        "transfer_max": float(random_draws.rho.max()),
        "transfer_largest_vs_rest": float(trans[trans.draw == -1].rho.iloc[0]),
        "hypotheses": verdicts(facts),
    }
    (RES / "extended.json").write_text(json.dumps(extended, indent=2, default=float))
    print(json.dumps({k: extended[k] for k in ("transfer_mean", "transfer_min", "transfer_max",
                                               "transfer_largest_vs_rest")}, indent=2))
    for h in extended["hypotheses"]:
        print(h["id"], h["result"], "|", h["evidence"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
