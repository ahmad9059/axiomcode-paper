#!/usr/bin/env python3
"""Aggregate the simulation into the numbers the paper reports.

Writes ``data/results/facts.json``; every measured number in the manuscript is
generated from it, so prose cannot drift from the results.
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

from harness_audit.analysis import (  # noqa: E402
    attach_labels,
    label_updates,
    paired_test,
    power_curve,
    summarize,
)

POLICIES = [
    "random", "stratified", "cheapest", "priciest", "hardest",
    "informative", "delta_corr", "strat_inf", "neyman",
]
PRETTY = {"delta_corr": "DeltaSelect", "informative": "Sensitivity"}


def main() -> int:
    results = ROOT.parent / "data/results"
    corpus = ROOT.parent / "data/corpus"
    corpus_lite = ROOT.parent / "data/corpus_lite"

    pairs = pd.read_csv(corpus / "pairs.csv")
    tasks = pd.read_csv(corpus / "tasks.csv")
    systems = pd.read_csv(corpus / "systems.csv")
    provenance = json.loads((corpus / "provenance.json").read_text())
    outcomes = pd.read_parquet(corpus / "outcomes.parquet")
    runs = pd.read_parquet(results / "runs_verified.parquet")
    runs_lite = pd.read_parquet(results / "runs_lite.parquet")
    seq = pd.read_parquet(results / "runs_sequential.parquet")
    seq_strict = pd.read_parquet(results / "runs_sequential_strict.parquet")
    group = pd.read_csv(results / "group_harm.csv")
    pairs_lite = pd.read_csv(corpus_lite / "pairs.csv")

    margin = 0.02
    labelled = label_updates(pairs, margin)
    summary = summarize(runs, pairs, margin)
    summary_lite = summarize(runs_lite, pairs_lite, margin)

    facts: dict = {}

    # ---- corpus ----------------------------------------------------------
    facts["corpus"] = {
        "n_systems": int(len(systems)),
        "n_systems_with_cost": int(systems.reported_cost.sum()),
        "n_tasks": int(len(tasks)),
        "n_repos": int(tasks.repo.nunique()),
        "largest_repo_share": float(tasks.repo.value_counts(normalize=True).iloc[0]),
        "largest_repo": str(tasks.repo.value_counts().index[0]),
        "n_pairs": int(len(pairs)),
        "n_models": int(pairs.model.nunique()),
        "n_harmful": int((labelled.label == "harmful").sum()),
        "n_useful": int((labelled.label == "useful").sum()),
        "n_neutral": int((labelled.label == "neutral").sum()),
        "n_harmful_strict": int((labelled.label_strict == "harmful").sum()),
        "median_abs_delta": float(pairs.delta_true.abs().median()),
        "harmful_median_delta": float(
            labelled[labelled.label == "harmful"].delta_true.median()
        ),
        "harmful_deltas": sorted(
            [round(float(x), 4) for x in labelled[labelled.label == "harmful"].delta_true]
        ),
        "cost_median_usd": float(tasks.cost_median_usd.median()),
        "cost_mean_usd": float(tasks.cost_median_usd.mean()),
        "cost_p90_usd": float(tasks.cost_median_usd.quantile(0.9)),
        "cost_max_usd": float(tasks.cost_median_usd.max()),
        "cost_min_usd": float(tasks.cost_median_usd.min()),
        "full_suite_cost_usd": float(2 * tasks.cost_median_usd.sum()),
        "mean_flip_rate": float(((pairs.n_gain + pairs.n_loss) / pairs.n_tasks).mean()),
        "median_flip_rate": float(((pairs.n_gain + pairs.n_loss) / pairs.n_tasks).median()),
        "selection_flow": provenance.get("selection_flow", {}),
    }

    # Cost vs informativeness.
    position = {s: i for i, s in enumerate(outcomes.columns)}
    matrix = outcomes.to_numpy(dtype=np.float32)
    base_cols = np.array([position[p.base_id] for p in pairs.itertuples()])
    cand_cols = np.array([position[p.cand_id] for p in pairs.itertuples()])
    sensitivity = np.abs(matrix[:, cand_cols] - matrix[:, base_cols]).mean(axis=1)
    rho, pval = stats.spearmanr(tasks.cost_median_usd, sensitivity)
    facts["corpus"]["cost_sensitivity_spearman"] = float(rho)
    facts["corpus"]["cost_sensitivity_p"] = float(pval)
    facts["corpus"]["cost_sensitivity_easy"] = float(
        sensitivity[np.argsort(tasks.cost_median_usd)[:100]].mean()
    )
    facts["corpus"]["cost_sensitivity_hard"] = float(
        sensitivity[np.argsort(tasks.cost_median_usd)[-100:]].mean()
    )

    def cell(policy, budget, rule, unit, metric):
        row = summary[
            (summary.policy == policy) & (summary.budget == budget)
            & (summary.rule == rule) & (summary.budget_unit == unit)
        ]
        return float(row[metric].iloc[0])

    budgets = sorted(summary[summary.budget_unit == "tasks"].budget.unique())
    facts["policies"] = POLICIES
    facts["budgets"] = [int(b) for b in budgets]

    for metric in ("detect", "false_accept", "harm_inconclusive", "false_reject",
                   "inconclusive_useful", "false_alarm_neutral", "decisive", "cost_usd", "n_tasks"):
        facts[metric] = {
            p: {str(int(b)): round(cell(p, b, "ci", "tasks", metric), 4) for b in budgets}
            for p in POLICIES
        }
        facts[f"{metric}_point"] = {
            p: {str(int(b)): round(cell(p, b, "point", "tasks", metric), 4) for b in budgets}
            for p in POLICIES
        }

    facts["detect_ci"] = {}
    for p in POLICIES:
        for b in (25, 50, 100, 200):
            row = summary[
                (summary.policy == p) & (summary.budget == b)
                & (summary.rule == "ci") & (summary.budget_unit == "tasks")
            ].iloc[0]
            facts["detect_ci"][f"{p}@{b}"] = [
                round(float(row.detect_lo), 4), round(float(row.detect_hi), 4)
            ]

    usd = sorted(summary[summary.budget_unit == "usd"].budget.unique())
    facts["usd_budgets"] = [float(u) for u in usd]
    facts["detect_usd"] = {
        p: {str(int(u)): round(cell(p, u, "ci", "usd", "detect"), 4) for u in usd}
        for p in POLICIES
    }
    facts["n_tasks_usd"] = {
        p: {str(int(u)): round(cell(p, u, "ci", "usd", "n_tasks"), 1) for u in usd}
        for p in POLICIES
    }

    # ---- effect-size strata ----------------------------------------------
    frame = attach_labels(runs, pairs, margin)
    frame = frame[(frame.budget_unit == "tasks")]
    strata = []
    bands = [(0, .02, "inside"), (.02, .05, "just"), (.05, .10, "clearly"), (.10, 1, "large")]
    for rule in ("ci", "point"):
        for lo, hi, name in bands:
            sub = frame[
                (frame.rule == rule)
                & frame.delta_true.between(-hi, -lo, inclusive="left")
            ]
            for budget in (25, 50, 100, 200, 400):
                part = sub[sub.budget == budget]
                if part.empty:
                    continue
                per_pair = part.groupby(["pair_id", "policy"]).decision.apply(
                    lambda s: pd.Series({
                        "reject_prob": float((s == "reject").mean()),
                        "accept_prob": float((s == "accept").mean()),
                    })
                ).unstack().reset_index()
                strata.append({
                    "rule": rule,
                    "stratum": name,
                    "budget": budget,
                    "detect": float(per_pair.reject_prob.mean()),
                    "accept": float(per_pair.accept_prob.mean()),
                    "n_cases": int(per_pair.pair_id.nunique()),
                })
    facts["strata"] = strata

    # ---- sequential ------------------------------------------------------
    seq_lab = seq.merge(labelled[["pair_id", "label"]], on="pair_id")
    seq_summary = []
    for policy, group_p in seq_lab.groupby("policy"):
        harmful = group_p[group_p.label == "harmful"]
        useful = group_p[group_p.label == "useful"]
        seq_summary.append({
            "policy": policy,
            "mean_tasks": float(group_p.n_tasks.mean()),
            "median_tasks": float(group_p.n_tasks.median()),
            "detect": float((harmful.decision == "reject").mean()),
            "false_accept": float((harmful.decision == "accept").mean()),
            "false_reject": float((useful.decision == "reject").mean()),
            "inconclusive": float((group_p.decision == "inconclusive").mean()),
            "cost_usd": float(group_p.cost_usd.mean()),
        })
    facts["sequential"] = seq_summary

    strict_lab = seq_strict.merge(labelled[["pair_id", "label"]], on="pair_id")
    strict_summary = []
    for policy, group_p in strict_lab.groupby("policy"):
        harmful = group_p[group_p.label == "harmful"]
        strict_summary.append({
            "policy": policy,
            "mean_tasks": float(group_p.n_tasks.mean()),
            "detect": float((harmful.decision == "reject").mean()),
            "false_accept": float((harmful.decision == "accept").mean()),
            "inconclusive": float((group_p.decision == "inconclusive").mean()),
            "cost_usd": float(group_p.cost_usd.mean()),
        })
    facts["sequential_strict"] = strict_summary

    # ---- power -----------------------------------------------------------
    power = power_curve(pairs, [0.02, 0.03, 0.04, 0.05, 0.08, 0.10, 0.15], margin=0.02, population_size=len(tasks))
    facts["power"] = power.round(4).to_dict(orient="records")

    # ---- group harm ------------------------------------------------------
    facts["group_harm"] = {
        "n": int(len(group)),
        "n_masked": int(group.masked.sum()),
        "share_masked": float(group.masked.mean()),
        "median_worst_repo_delta": float(group.worst_repo_delta.median()),
        "worst": float(group.worst_repo_delta.min()),
    }

    # ---- paired comparisons ---------------------------------------------
    facts["paired"] = {
        f"{a}_vs_{b}@{budget}": paired_test(runs, pairs, margin, a, b, "tasks", budget, "ci")
        for a, b in [
            ("delta_corr", "random"),
            ("informative", "random"),
            ("stratified", "random"),
            ("cheapest", "random"),
            ("delta_corr", "informative"),
            ("neyman", "random"),
        ]
        for budget in (50, 100, 200)
    }

    # ---- restricted to the strict (interval-excluding) population --------
    strict = summary.copy()
    strict_harm = labelled[labelled.label_strict == "harmful"].pair_id
    # recompute detection on the strict subset directly from the runs
    frame_strict = attach_labels(runs, pairs, margin)
    frame_strict = frame_strict[
        (frame_strict.rule == "ci") & (frame_strict.budget_unit == "tasks")
        & (frame_strict.label_strict == "harmful")
    ]
    strict_rows = []
    for policy in ("delta_corr", "informative", "random"):
        for budget in (50, 100, 200):
            part = frame_strict[(frame_strict.policy == policy) & (frame_strict.budget == budget)]
            strict_rows.append({
                "policy": policy,
                "budget": budget,
                "detect": float((part.decision == "reject").mean()),
                "n": int(part.pair_id.nunique()),
            })
    facts["strict"] = strict_rows

    # ---- lite replication ------------------------------------------------
    lite_lab = label_updates(pairs_lite, margin)
    facts["lite"] = {
        "n_pairs": int(len(pairs_lite)),
        "n_harmful": int((lite_lab.label == "harmful").sum()),
        "n_useful": int((lite_lab.label == "useful").sum()),
    }
    for budget in (50, 100):
        facts["lite"][f"detect_{budget}"] = {
            p: round(cell_lite(summary_lite, p, budget), 4) for p in POLICIES
        }
    facts["lite"]["paired_100"] = paired_test(
        runs_lite, pairs_lite, margin, "delta_corr", "random", "tasks", 100, "ci"
    )

    (results / "facts.json").write_text(json.dumps(facts, indent=2, default=float))
    print(json.dumps({k: facts[k] for k in ("corpus", "lite", "group_harm")}, indent=2, default=float))
    print(f"\nwrote {results / 'facts.json'}")
    return 0


def cell_lite(summary: pd.DataFrame, policy: str, budget: int) -> float:
    row = summary[
        (summary.policy == policy) & (summary.budget == budget)
        & (summary.rule == "ci") & (summary.budget_unit == "tasks")
    ]
    return float(row.detect.iloc[0]) if len(row) else float("nan")


if __name__ == "__main__":
    raise SystemExit(main())
