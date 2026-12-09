#!/usr/bin/env python3
"""Aggregate the simulation into the numbers and tables the paper reports.

Writes a machine-readable ``facts.json`` (every number cited in the paper comes
from here, so the manuscript cannot drift from the results) plus CSV tables and
LaTeX table fragments.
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
    decision_table,
    detection_threshold,
    label_updates,
    mcnemar,
    power_curve,
    summarize,
)

PAPER_TABLES = ROOT.parent / "paper" / "tables"


def main() -> int:
    results = ROOT.parent / "data/results"
    corpus = ROOT.parent / "data/corpus"
    corpus_lite = ROOT.parent / "data/corpus_lite"
    PAPER_TABLES.mkdir(parents=True, exist_ok=True)

    pairs = pd.read_csv(corpus / "pairs.csv")
    tasks = pd.read_csv(corpus / "tasks.csv")
    systems = pd.read_csv(corpus / "systems.csv")
    outcomes = pd.read_parquet(corpus / "outcomes.parquet")
    runs = pd.read_parquet(results / "runs_verified.parquet")
    runs_lite = pd.read_parquet(results / "runs_lite.parquet")
    seq = pd.read_parquet(results / "runs_sequential.parquet")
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
        "median_abs_delta": float(pairs.delta_true.abs().median()),
        "harmful_median_delta": float(labelled[labelled.label == "harmful"].delta_true.median()),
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
    }

    # Cost vs informativeness: are expensive tasks more informative?
    task_stats = tasks.copy()
    # Sensitivity per task across all pairs (vectorised: instances x pairs).
    position = {s: i for i, s in enumerate(outcomes.columns)}
    matrix = outcomes.to_numpy(dtype=np.float32)
    base_cols = np.array([position[p.base_id] for p in pairs.itertuples()])
    cand_cols = np.array([position[p.cand_id] for p in pairs.itertuples()])
    task_stats["sensitivity"] = np.abs(
        matrix[:, cand_cols] - matrix[:, base_cols]
    ).mean(axis=1)
    rho, pval = stats.spearmanr(task_stats.cost_median_usd, task_stats.sensitivity)
    facts["corpus"]["cost_sensitivity_spearman"] = float(rho)
    facts["corpus"]["cost_sensitivity_p"] = float(pval)
    facts["corpus"]["cost_sensitivity_easy"] = float(
        task_stats.nsmallest(100, "cost_median_usd").sensitivity.mean()
    )
    facts["corpus"]["cost_sensitivity_hard"] = float(
        task_stats.nlargest(100, "cost_median_usd").sensitivity.mean()
    )

    # ---- headline policy results ------------------------------------------
    def cell(policy, budget, rule, unit, metric):
        row = summary[
            (summary.policy == policy)
            & (summary.budget == budget)
            & (summary.rule == rule)
            & (summary.budget_unit == unit)
        ]
        return float(row[metric].iloc[0])

    budgets = sorted(summary[summary.budget_unit == "tasks"].budget.unique())
    policies = [
        "random", "stratified", "cheapest", "priciest", "hardest",
        "informative", "delta_corr", "strat_inf", "neyman",
    ]
    facts["policies"] = policies
    facts["budgets"] = [int(b) for b in budgets]

    facts["detect"] = {
        p: {str(int(b)): round(cell(p, b, "ci", "tasks", "detect"), 4) for b in budgets}
        for p in policies
    }
    facts["false_accept_ci"] = {
        p: {str(int(b)): round(cell(p, b, "ci", "tasks", "false_accept"), 4) for b in budgets}
        for p in policies
    }
    facts["detect_point"] = {
        p: {str(int(b)): round(cell(p, b, "point", "tasks", "detect"), 4) for b in budgets}
        for p in policies
    }
    facts["false_accept_point"] = {
        p: {str(int(b)): round(cell(p, b, "point", "tasks", "false_accept"), 4) for b in budgets}
        for p in policies
    }
    facts["inconclusive_useful"] = {
        p: {str(int(b)): round(
            float(summary[(summary.policy == p) & (summary.budget == b)
                          & (summary.rule == "ci") & (summary.budget_unit == "tasks")
                          ].inconclusive_useful.iloc[0]), 4)
            for b in budgets}
        for p in policies
    }
    facts["decisive"] = {
        p: {str(int(b)): round(cell(p, b, "ci", "tasks", "decisive"), 4) for b in budgets}
        for p in policies
    }
    facts["inconclusive_harmful"] = {
        p: {str(int(b)): round(cell(p, b, "ci", "tasks", "harm_inconclusive"), 4) for b in budgets}
        for p in policies
    }
    facts["false_reject"] = {
        p: {str(int(b)): round(cell(p, b, "ci", "tasks", "false_reject"), 4) for b in budgets}
        for p in policies
    }
    facts["false_alarm_neutral"] = {
        p: {str(int(b)): round(cell(p, b, "ci", "tasks", "false_alarm_neutral"), 4) for b in budgets}
        for p in policies
    }
    facts["mean_cost_at_budget"] = {
        p: {str(int(b)): round(cell(p, b, "ci", "tasks", "cost_usd"), 2) for b in budgets}
        for p in policies
    }
    facts["mean_tasks_at_budget"] = {
        p: {str(int(b)): round(cell(p, b, "ci", "tasks", "n_tasks"), 1) for b in budgets}
        for p in policies
    }

    # intervals at a few budgets
    facts["detect_ci"] = {}
    for p in policies:
        for b in (25, 50, 100, 200):
            row = summary[
                (summary.policy == p) & (summary.budget == b)
                & (summary.rule == "ci") & (summary.budget_unit == "tasks")
            ].iloc[0]
            facts["detect_ci"][f"{p}@{b}"] = [
                round(float(row.detect_lo), 4), round(float(row.detect_hi), 4)
            ]

    # USD budgets
    usd = sorted(summary[summary.budget_unit == "usd"].budget.unique())
    facts["usd_budgets"] = [float(u) for u in usd]
    facts["detect_usd"] = {
        p: {str(int(u)): round(cell(p, u, "ci", "usd", "detect"), 4) for u in usd}
        for p in policies
    }
    facts["mean_tasks_usd"] = {
        p: {str(int(u)): round(cell(p, u, "ci", "usd", "n_tasks"), 1) for u in usd}
        for p in policies
    }

    # ---- effect-size strata ----------------------------------------------
    strata = []
    for rule in ("ci", "point"):
        frame = attach_labels(runs, pairs, margin)
        frame = frame[(frame.budget_unit == "tasks") & (frame.rule == rule)]
        for lo, hi, name in [(0, .03, "tiny"), (.03, .05, "small"), (.05, .10, "medium"), (.10, 1, "large")]:
            # Detection is only meaningful for updates that actually regressed.
            sub = frame[frame.delta_true.between(-hi, -lo, inclusive="left")]
            for budget in (25, 50, 100, 200, 400):
                part = sub[sub.budget == budget]
                if part.empty:
                    continue
                by = (
                    part.groupby(["pair_id", "policy"]).decision
                    .agg(lambda s: s.value_counts().idxmax())
                    .reset_index()
                )
                strata.append({
                    "rule": rule,
                    "stratum": name,
                    "budget": budget,
                    "detect": float((by.decision == "reject").mean()),
                    "accept": float((by.decision == "accept").mean()),
                    "inconclusive": float((by.decision == "inconclusive").mean()),
                    "n_cases": int(by.pair_id.nunique()),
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

    # ---- power -----------------------------------------------------------
    power = power_curve(pairs, [0.01, 0.02, 0.03, 0.05, 0.08, 0.10])
    facts["power"] = power.round(4).to_dict(orient="records")

    # ---- group harm ------------------------------------------------------
    facts["group_harm"] = {
        "n": int(len(group)),
        "n_masked": int(group.masked.sum()),
        "share_masked": float(group.masked.mean()),
        "median_worst_repo_delta": float(group.worst_repo_delta.median()),
        "worst": float(group.worst_repo_delta.min()),
        "masked_examples": group[group.masked].nlargest(3, "aggregate")[
            ["pair_id", "aggregate", "worst_repo", "worst_repo_delta"]
        ].round(4).to_dict(orient="records"),
    }

    # ---- paired comparisons ---------------------------------------------
    def mcn(a, b, budget):
        return mcnemar(runs, pairs, margin, a, b, "tasks", budget, "ci")

    facts["mcnemar"] = {
        f"{a}_vs_{b}@{budget}": mcn(a, b, budget)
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

    # lite replication: same comparisons
    facts["lite"] = {
        "n_pairs": int(len(pairs_lite)),
        "n_harmful": int((label_updates(pairs_lite, margin).label == "harmful").sum()),
        "n_useful": int((label_updates(pairs_lite, margin).label == "useful").sum()),
        "detect": {},
    }
    for p in policies:
        row = summary_lite[
            (summary_lite.policy == p) & (summary_lite.budget == 50)
            & (summary_lite.rule == "ci") & (summary_lite.budget_unit == "tasks")
        ]
        if len(row):
            facts["lite"]["detect"][p] = round(float(row.detect.iloc[0]), 4)
        row = summary_lite[
            (summary_lite.policy == p) & (summary_lite.budget == 100)
            & (summary_lite.rule == "ci") & (summary_lite.budget_unit == "tasks")
        ]
        if len(row):
            facts["lite"].setdefault("detect_100", {})[p] = round(float(row.detect.iloc[0]), 4)
    facts["lite"]["mcnemar_delta_corr_random_100"] = mcnemar(
        runs_lite, pairs_lite, margin, "delta_corr", "random", "tasks", 100, "ci"
    )

    (results / "facts.json").write_text(json.dumps(facts, indent=2, default=float))

    # ---- LaTeX tables ----------------------------------------------------
    _write_tables(facts, summary)
    print(json.dumps({k: facts[k] for k in ("corpus", "lite", "group_harm")}, indent=2, default=float))
    print(f"\nwrote {results / 'facts.json'}")
    return 0


def _tex_escape(text: str) -> str:
    return text.replace("_", r"\_")


def _write_tables(facts: dict, summary: pd.DataFrame) -> None:
    policies = facts["policies"]
    names = {
        "random": "Random",
        "stratified": "Stratified random",
        "cheapest": "Cheapest first",
        "priciest": "Priciest first",
        "hardest": "Hardest first",
        "informative": "Sensitivity-ranked",
        "delta_corr": "DeltaSelect-style",
        "strat_inf": "Stratified + sensitive",
        "neyman": "Cost-aware (Neyman)",
    }

    # Table: detection + false acceptance at 50 / 200 tasks
    lines = [
        r"\begin{tabular}{lrrrrrr}",
        r"\toprule",
        r" & \multicolumn{2}{c}{25 tasks} & \multicolumn{2}{c}{50 tasks} & \multicolumn{2}{c}{200 tasks} \\",
        r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}",
        r"Policy & Detect & FA & Detect & FA & Detect & FA \\",
        r"\midrule",
    ]
    for p in policies:
        cells = []
        for b in (25, 50, 200):
            cells.append(f"{facts['detect'][p][str(b)]*100:.0f}")
            cells.append(f"{facts['false_accept_ci'][p][str(b)]*100:.0f}")
        lines.append(f"{names[p]} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (PAPER_TABLES / "policy-grid.tex").write_text("\n".join(lines) + "\n")

    # Table: cost of each policy at matched task budget
    lines = [
        r"\begin{tabular}{lrrrr}",
        r"\toprule",
        r"Policy & 50 tasks & 200 tasks & 400 tasks & USD for 200 \\",
        r"\midrule",
    ]
    for p in policies:
        c50 = facts["mean_cost_at_budget"][p]["50"]
        c200 = facts["mean_cost_at_budget"][p]["200"]
        c400 = facts["mean_cost_at_budget"][p]["400"]
        n200 = facts["mean_tasks_at_budget"][p]["200"]
        lines.append(f"{names[p]} & \\${c50:.0f} & \\${c200:.0f} & \\${c400:.0f} & {n200:.0f} tasks \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (PAPER_TABLES / "policy-cost.tex").write_text("\n".join(lines) + "\n")

    # Table: power
    lines = [
        r"\begin{tabular}{lrrr}",
        r"\toprule",
        r"True effect & Median tasks & 90th pct.\ tasks & Detectable on 500? \\",
        r"\midrule",
    ]
    for row in facts["power"]:
        lines.append(
            f"{row['margin']*100:.0f} pp & {row['median_tasks']:.0f} & "
            f"{row['p90_tasks']:.0f} & {row['share_detectable']*100:.0f}\\% \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}"]
    (PAPER_TABLES / "power.tex").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
