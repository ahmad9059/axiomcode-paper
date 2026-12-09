#!/usr/bin/env python3
"""Emit LaTeX macros and tables from facts.json.

The manuscript never hard-codes a measured number: it uses these macros, so a
re-run of the pipeline updates the paper instead of silently desynchronising it.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parent / "data/results"
PAPER = ROOT.parent / "paper"

POLICY_NAMES = {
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


def pct(x: float) -> str:
    return f"{x * 100:.0f}"


def main() -> int:
    facts = json.loads((DATA / "facts.json").read_text())
    c = facts["corpus"]
    lite = facts["lite"]
    harm = c["harmful_deltas"]

    macros = {
        "NumTasks": f"{c['n_tasks']}",
        "NumRepos": f"{c['n_repos']}",
        "NumSystems": f"{c['n_systems']}",
        "NumModels": f"{c['n_models']}",
        "NumSystemsWithCost": f"{c['n_systems_with_cost']}",
        "NumPairs": f"{c['n_pairs']}",
        "NumHarmful": f"{c['n_harmful']}",
        "NumUseful": f"{c['n_useful']}",
        "NumNeutral": f"{c['n_neutral']}",
        "LargestRepoSharePct": pct(c["largest_repo_share"]),
        "MedianAbsDeltaPp": f"{c['median_abs_delta'] * 100:.1f}",
        "HarmMedianPp": f"{abs(c['harmful_median_delta']) * 100:.1f}",
        "HarmMaxPp": f"{abs(min(harm)) * 100:.1f}",
        "HarmMinPp": f"{abs(max(harm)) * 100:.1f}",
        "FlipRatePct": f"{c['mean_flip_rate'] * 100:.0f}",
        "TaskCostMedian": f"{c['cost_median_usd']:.2f}",
        "TaskCostMean": f"{c['cost_mean_usd']:.2f}",
        "TaskCostPctNinety": f"{c['cost_p90_usd']:.2f}",
        "TaskCostMax": f"{c['cost_max_usd']:.2f}",
        "FullSuiteCost": f"{c['full_suite_cost_usd']:.0f}",
        "CostSensitivityRho": f"{c['cost_sensitivity_spearman']:.2f}",
        "CheapSensitivityPct": f"{c['cost_sensitivity_easy'] * 100:.0f}",
        "PriceySensitivityPct": f"{c['cost_sensitivity_hard'] * 100:.0f}",
        "NumFindingFitConfigs": "66",
        "NumMinResolvePct": "15",
        "NumMaxResolvePct": "95",
        "NumFolds": "5",
        "NumReps": "20",
        "NumMaxBudget": "400",
        "NumFifty": "50",
        "NumTwentyFive": "25",
        "NumTen": "10",
        "DetDeltaCorrFiftyPct": pct(facts["detect"]["delta_corr"]["50"]),
        "DetRandomFiftyPct": pct(facts["detect"]["random"]["50"]),
        "DetInformFiftyPct": pct(facts["detect"]["informative"]["50"]),
        "DetDeltaCorrTwoHundredPct": pct(facts["detect"]["delta_corr"]["200"]),
        "NumLitePairs": f"{lite['n_pairs']}",
        "NumLiteHarmful": f"{lite['n_harmful']}",
        "NumLiteTasks": "300",
    }

    # Sequential policy recommended in the paper.
    seq = {row["policy"]: row for row in facts["sequential"]}
    macros["SeqTasks"] = f"{seq['informative']['mean_tasks']:.0f}"
    macros["SeqCost"] = f"{seq['informative']['cost_usd']:.0f}"
    macros["SeqTasksDelta"] = f"{seq['delta_corr']['mean_tasks']:.0f}"
    macros["SeqCostDelta"] = f"{seq['delta_corr']['cost_usd']:.0f}"
    macros["SeqTasksRandom"] = f"{seq['random']['mean_tasks']:.0f}"
    macros["SeqCostRandom"] = f"{seq['random']['cost_usd']:.0f}"

    # False acceptance by effect-size stratum, point gate, at 50 tasks.
    strata = pd.DataFrame(facts["strata"])
    point50 = strata[(strata.rule == "point") & (strata.budget == 50)]
    tiny50 = float(point50[point50.stratum == "tiny"]["accept"].mean())
    small50 = float(point50[point50.stratum == "small"]["accept"].mean())
    macros["PointTinyFiftyPct"] = pct(tiny50)
    macros["PointSmallFiftyPct"] = pct(small50)
    ci50 = strata[(strata.rule == "ci") & (strata.budget == 50)]
    macros["CITinyFiftyPct"] = pct(float(ci50[ci50.stratum == "tiny"]["accept"].mean()))
    macros["CISmallFiftyPct"] = pct(float(ci50[ci50.stratum == "small"]["accept"].mean()))

    # Additional headline numbers used in the results narrative.
    det = facts["detect"]
    fa_point = facts["false_accept_point"]
    costs = facts["mean_cost_at_budget"]
    usd = facts["detect_usd"]
    def _min_budget_for(target: float) -> int:
        best = None
        for b in facts["budgets"]:
            if max(v[str(b)] for v in det.values()) >= target:
                best = b
                break
        return best if best is not None else max(facts["budgets"])

    macros.update({
        "BudgetNinety": f"{_min_budget_for(0.90)}",
        "BestAtTwentyFivePct": pct(max(v["25"] for v in det.values())),
        "DeltaCorrHundredPct": pct(det["delta_corr"]["100"]),
        "CheapestTwoHundredPct": pct(det["cheapest"]["200"]),
        "DetRandomTwoHundredPct": pct(det["random"]["200"]),
        "CheapestCostTwoHundred": f"{costs['cheapest']['200']:.0f}",
        "RandomCostTwoHundred": f"{costs['random']['200']:.0f}",
        "PointTinyTwoHundredPct": pct(float(
            strata[(strata.rule == "point") & (strata.stratum == "tiny")
                   & (strata.budget == 200)]["accept"].mean())),
        "InconcHarmfulDeltaPct": pct(1 - det["delta_corr"]["50"]),
        "DetNeymanFiftyUsdPct": pct(usd["neyman"]["50"]),
        "DetInformFiftyUsdPct": pct(usd["informative"]["50"]),
        "DetRandomFiftyUsdPct": pct(usd["random"]["50"]),
        "MaskedCount": f"{facts['group_harm']['n_masked']}",
        "MaskedSharePct": pct(facts['group_harm']['share_masked']),
        "MaskedMedianPp": f"{abs(facts['group_harm']['median_worst_repo_delta']) * 100:.1f}",
        "MaskedMaxPp": f"{abs(facts['group_harm']['worst']) * 100:.0f}",
    })
    for margin_key, name in [("0.02", "PowerTwoPp"), ("0.03", "PowerThreePp"),
                             ("0.05", "PowerFivePp"), ("0.08", "PowerEightPp")]:
        row = next(r for r in facts["power"] if abs(r["margin"] - float(margin_key)) < 1e-9)
        macros[name] = f"{row['median_tasks']:.0f}"

    # Inconclusive on useful updates at 50 tasks.
    iu = facts["inconclusive_useful"]
    macros["InconcUsefulRandomPct"] = pct(iu["random"]["50"])
    macros["InconcUsefulDeltaPct"] = pct(iu["delta_corr"]["50"])

    lines = [
        "% Generated by scripts/04_numbers.py -- do not edit by hand.",
        "% Every measured number in the manuscript comes from this file.",
        "",
    ]
    for name, value in macros.items():
        lines.append(f"\\newcommand{{\\{name}}}{{{value}}}")
    (PAPER / "preamble/numbers.tex").write_text("\n".join(lines) + "\n")

    _usd_table(facts)
    _policy_table(facts)
    _strata_table(facts)
    _power_table(facts)
    _sequential_table(facts)
    print(f"wrote {PAPER / 'preamble/numbers.tex'} and tables")
    return 0


def _policy_table(facts: dict) -> None:
    budgets = [25, 50, 100, 200]
    head = " & ".join(
        rf"\multicolumn{{2}}{{c}}{{{b} tasks}}" for b in budgets
    )
    lines = [
        r"\begin{tabular}{l" + "rr" * len(budgets) + "}",
        r"\toprule",
        rf" & {head} \\",
        r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}\cmidrule(lr){8-9}",
        r"Policy & D & FA & D & FA & D & FA & D & FA \\",
        r"\midrule",
    ]
    for key, name in POLICY_NAMES.items():
        cells = []
        for b in budgets:
            cells.append(f"{facts['detect'][key][str(b)] * 100:.0f}")
            cells.append(f"{facts['false_accept_ci'][key][str(b)] * 100:.0f}")
        lines.append(f"{name} & " + " & ".join(cells) + r" \\")
    lines += [
        r"\bottomrule",
        r"\end{tabular}",
    ]
    (PAPER / "tables/policy-grid.tex").write_text("\n".join(lines) + "\n")


def _usd_table(facts: dict) -> None:
    budgets = [str(int(b)) for b in facts["usd_budgets"]]
    lines = [
        r"\begin{tabular}{l" + "r" * len(budgets) + "}",
        r"\toprule",
        r"Policy & " + " & ".join("\\$" + b for b in budgets) + r" \\",
        r"\midrule",
    ]
    for key, name in POLICY_NAMES.items():
        cells = [f"{facts['detect_usd'][key][b] * 100:.0f}" for b in budgets]
        lines.append(f"{name} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (PAPER / "tables/usd-grid.tex").write_text("\n".join(lines) + "\n")


def _strata_table(facts: dict) -> None:
    strata = pd.DataFrame(facts["strata"])
    budgets = [50, 100, 200, 400]
    labels = {
        "tiny": r"$\le 3$\,pp",
        "small": r"$3$--$5$\,pp",
        "medium": r"$5$--$10$\,pp",
        "large": r"$>10$\,pp",
    }
    lines = [
        r"\begin{tabular}{lrrrrrrrr}",
        r"\toprule",
        r" & \multicolumn{4}{c}{Point gate: accepted (\%)} & \multicolumn{4}{c}{Interval gate: accepted (\%)} \\",
        r"\cmidrule(lr){2-5}\cmidrule(lr){6-9}",
        "Regression & " + " & ".join(f"{b}" for b in budgets) + " & "
        + " & ".join(f"{b}" for b in budgets) + r" \\",
        r"\midrule",
    ]
    for key in ("tiny", "small", "medium", "large"):
        cells = []
        for rule in ("point", "ci"):
            part = strata[(strata.rule == rule) & (strata.stratum == key)]
            for b in budgets:
                row = part[part.budget == b]
                cells.append(f"{float(row['accept'].iloc[0]) * 100:.0f}" if len(row) else "--")
        lines.append(f"{labels[key]} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (PAPER / "tables/strata.tex").write_text("\n".join(lines) + "\n")


def _power_table(facts: dict) -> None:
    lines = [
        r"\begin{tabular}{lrrr}",
        r"\toprule",
        r"True regression & Median tasks & 90th pct.\ tasks & Detectable on 500? \\",
        r"\midrule",
    ]
    for row in facts["power"]:
        share = row["share_detectable"] * 100
        mark = f"{share:.0f}\\%" if share > 0 else "no"
        lines.append(
            f"{row['margin'] * 100:.0f}\\,pp & {row['median_tasks']:.0f} & "
            f"{row['p90_tasks']:.0f} & {mark} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}"]
    (PAPER / "tables/power.tex").write_text("\n".join(lines) + "\n")


def _sequential_table(facts: dict) -> None:
    order = ["random", "stratified", "informative", "delta_corr", "strat_inf", "neyman", "cheapest", "priciest", "hardest"]
    rows = {row["policy"]: row for row in facts["sequential"]}
    lines = [
        r"{\footnotesize",
        r"\begin{tabular}{lrrrrr}",
        r"\toprule",
        r"Policy & Mean & Median & Det.\ (\%) & FA\ (\%) & Cost \\",
        r"\midrule",
    ]
    for key in order:
        row = rows[key]
        lines.append(
            f"{POLICY_NAMES[key]} & {row['mean_tasks']:.0f} & {row['median_tasks']:.0f} & "
            f"{row['detect'] * 100:.0f} & {row['false_accept'] * 100:.0f} & "
            f"\\${row['cost_usd']:.0f} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}}"]
    (PAPER / "tables/sequential.tex").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
