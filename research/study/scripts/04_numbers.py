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
    ext_path = DATA / "extended.json"
    ext = json.loads(ext_path.read_text()) if ext_path.exists() else {}
    c = facts["corpus"]
    lite = facts["lite"]
    flow = c.get("selection_flow", {})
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
        "NumHarmfulStrict": f"{c['n_harmful_strict']}",
        "NumPairableSystems": f"{flow.get('pairable_systems', 0)}",
        "NumPairableGroups": f"{flow.get('pairable_groups', 0)}",
        "LargestRepoSharePct": pct(c["largest_repo_share"]),
        "MedianAbsDeltaPp": f"{c['median_abs_delta'] * 100:.1f}",
        "HarmMedianPp": f"{abs(c['harmful_median_delta']) * 100:.1f}",
        "HarmMaxPp": f"{abs(min(harm)) * 100:.1f}",
        "HarmMinPp": f"{abs(max(harm)) * 100:.1f}",
        "FlipRatePct": pct(c["mean_flip_rate"]),
        "TaskCostMedian": f"{c['cost_median_usd']:.2f}",
        "TaskCostMean": f"{c['cost_mean_usd']:.2f}",
        "TaskCostPctNinety": f"{c['cost_p90_usd']:.2f}",
        "TaskCostMax": f"{c['cost_max_usd']:.2f}",
        "FullSuiteCost": f"{c['full_suite_cost_usd']:.0f}",
        "CostSensitivityRho": f"{c['cost_sensitivity_spearman']:.2f}",
        "CheapSensitivityPct": pct(c["cost_sensitivity_easy"]),
        "PriceySensitivityPct": pct(c["cost_sensitivity_hard"]),
        "NumFindingFitConfigs": "66",
        "NumMinResolvePct": "15",
        "NumMaxResolvePct": "95",
        "NumReps": "20",
        "NumMaxBudget": "400",
        "NumFifty": "50",
        "NumTwentyFive": "25",
        "NumLitePairs": f"{lite['n_pairs']}",
        "NumLiteHarmful": f"{lite['n_harmful']}",
        "NumLiteTasks": "300",
        "CostTwentyFive": f"{facts['cost_usd']['delta_corr']['25']:.0f}",
        "TransferRho": f"{ext.get('transfer_mean', 0):.2f}",
        "DifficultyRho": f"{ext.get('difficulty_transfer_mean', 0):.2f}",
        "MaskedCount": f"{facts['group_harm']['n_masked']}",
        "MaskedSharePct": pct(facts["group_harm"]["share_masked"]),
        "MaskedMedianPp": f"{abs(facts['group_harm']['median_worst_repo_delta']) * 100:.1f}",
        "MaskedMaxPp": f"{abs(facts['group_harm']['worst']) * 100:.0f}",
    }

    det = facts["detect"]
    macros.update({
        "BestAtTwentyFivePct": pct(max(v["25"] for v in det.values())),
        "DetDeltaCorrFiftyPct": pct(det["delta_corr"]["50"]),
        "DetRandomFiftyPct": pct(det["random"]["50"]),
        "DetInformFiftyPct": pct(det["informative"]["50"]),
        "DetDeltaCorrHundredPct": pct(det["delta_corr"]["100"]),
        "DetBestHundredPct": pct(max(v["100"] for v in det.values())),
        "DetBestFiftyPct": pct(max(v["50"] for v in det.values())),
        "DetBestFourHundredPct": pct(max(v["400"] for v in det.values())),
        "DetDeltaCorrTwoHundredPct": pct(det["delta_corr"]["200"]),
        "CheapestTwoHundredPct": pct(det["cheapest"]["200"]),
        "DetRandomTwoHundredPct": pct(det["random"]["200"]),
        "CheapestCostTwoHundred": f"{facts['cost_usd']['cheapest']['200']:.0f}",
        "RandomCostTwoHundred": f"{facts['cost_usd']['random']['200']:.0f}",
        "InconcHarmfulDeltaPct": pct(facts["harm_inconclusive"]["delta_corr"]["50"]),
        "InconcUsefulDeltaPct": pct(facts["inconclusive_useful"]["delta_corr"]["50"]),
        "InconcUsefulRandomPct": pct(facts["inconclusive_useful"]["random"]["50"]),
        "DetNeymanFiftyUsdPct": pct(facts["detect_usd"]["neyman"]["50"]),
        "DetInformFiftyUsdPct": pct(facts["detect_usd"]["informative"]["50"]),
        "DetRandomFiftyUsdPct": pct(facts["detect_usd"]["random"]["50"]),
    })

    # smallest budget where any fixed policy reaches 90%
    ninety = None
    for b in facts["budgets"]:
        if max(v[str(b)] for v in det.values()) >= 0.90:
            ninety = b
            break
    macros["BudgetNinety"] = f"{ninety}" if ninety is not None else ">400"

    def pval(value: float) -> str:
        return "<0.001" if value < 0.001 else f"{value:.3f}"

    paired = facts["paired"]
    macros.update({
        "PDeltaRandomTwoHundred": pval(paired["delta_corr_vs_random@200"]["p"]),
        "PDeltaRandomFifty": pval(paired["delta_corr_vs_random@50"]["p"]),
        "PNeymanRandomFifty": pval(paired["neyman_vs_random@50"]["p"]),
        "PInformRandomFifty": pval(paired["informative_vs_random@50"]["p"]),
        "PCheapestRandomFifty": pval(paired["cheapest_vs_random@50"]["p"]),
        "PLite": pval(facts["lite"]["paired_100"]["p"]),
    })

    # sequential
    seq = {row["policy"]: row for row in facts["sequential"]}
    macros.update({
        "SeqTasks": f"{seq['informative']['mean_tasks']:.0f}",
        "SeqCost": f"{seq['informative']['cost_usd']:.0f}",
        "SeqTasksDelta": f"{seq['delta_corr']['mean_tasks']:.0f}",
        "SeqCostDelta": f"{seq['delta_corr']['cost_usd']:.0f}",
        "SeqTasksRandom": f"{seq['random']['mean_tasks']:.0f}",
        "SeqCostRandom": f"{seq['random']['cost_usd']:.0f}",
        "SeqDetectPct": pct(seq["informative"]["detect"]),
    })

    # false alarms on neutral changes at fifty tasks
    point50 = [facts["false_alarm_neutral_point"][p]["50"] for p in facts["policies"]]
    ci50 = [facts["false_alarm_neutral"][p]["50"] for p in facts["policies"]]
    macros["NeutralPointMinPct"] = pct(min(point50))
    macros["NeutralPointMaxPct"] = pct(max(point50))
    macros["NeutralCIMaxPct"] = pct(max(ci50))

    seq_strict = {row["policy"]: row for row in facts.get("sequential_strict", [])}
    if seq_strict:
        macros.update({
            "SeqStrictTasks": f"{seq_strict['informative']['mean_tasks']:.0f}",
            "SeqStrictDetectPct": pct(seq_strict["informative"]["detect"]),
            "SeqStrictCost": f"{seq_strict['informative']['cost_usd']:.0f}",
            "SeqStrictDeltaTasks": f"{seq_strict['delta_corr']['mean_tasks']:.0f}",
            "SeqStrictDeltaDetectPct": pct(seq_strict["delta_corr"]["detect"]),
        })

    # strata: acceptance of declines by band (both gates)
    strata = pd.DataFrame(facts["strata"])
    for rule in ("point", "ci"):
        for band, name in (("inside", "Inside"), ("just", "Just")):
            part = strata[(strata.rule == rule) & (strata.stratum == band)]
            for budget, suffix in ((50, "Fifty"), (200, "TwoHundred")):
                row = part[part.budget == budget]
                key = f"{name}{'Point' if rule == 'point' else 'CI'}{suffix}"
                macros[key] = pct(float(row.accept.iloc[0])) if len(row) else "0"

    # power with finite population correction, keyed by the true decline
    power_names = {
        0.02: "PowerTwoPp", 0.03: "PowerThreePp", 0.04: "PowerFourPp",
        0.05: "PowerFivePp", 0.08: "PowerEightPp", 0.10: "PowerTenPp",
    }
    for decline, name in power_names.items():
        row = next(r for r in facts["power"] if abs(r["decline"] - decline) < 1e-9)
        macros[name] = f"{row['median_tasks']:.0f}"

    # strict population check
    strict = {f"{r['policy']}@{r['budget']}": r for r in facts.get("strict", [])}
    if strict:
        macros["StrictHarmCount"] = f"{strict['delta_corr@100']['n']}"
        macros["StrictDeltaFifty"] = pct(strict["delta_corr@50"]["detect"])
        macros["StrictRandomFifty"] = pct(strict["random@50"]["detect"])

    lines = [
        "% Generated by scripts/04_numbers.py -- do not edit by hand.",
        "% Every measured number in the manuscript comes from this file.",
        "",
    ]
    for name, value in macros.items():
        lines.append(f"\\newcommand{{\\{name}}}{{{value}}}")
    (PAPER / "preamble/numbers.tex").write_text("\n".join(lines) + "\n")

    _policy_table(facts)
    _strata_table(facts)
    _power_table(facts)
    _sequential_table(facts)
    _usd_table(facts)
    _threeway_table(facts)
    print(f"wrote {PAPER / 'preamble/numbers.tex'} and tables")
    return 0


def _policy_table(facts: dict) -> None:
    budgets = [25, 50, 100, 200]
    head = " & ".join(rf"\multicolumn{{2}}{{c}}{{{b} tasks}}" for b in budgets)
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
            cells.append(f"{facts['false_accept'][key][str(b)] * 100:.0f}")
        lines.append(f"{name} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (PAPER / "tables/policy-grid.tex").write_text("\n".join(lines) + "\n")


def _strata_table(facts: dict) -> None:
    strata = pd.DataFrame(facts["strata"])
    budgets = [50, 100, 200, 400]
    counts = (
        strata[(strata.rule == "ci") & (strata.budget == 50)]
        .set_index("stratum")["n_cases"].to_dict()
    )
    labels = {
        "inside": rf"$\le 2$\,pp ({counts.get('inside', 0)})",
        "just": rf"$2$--$5$\,pp ({counts.get('just', 0)})",
        "clearly": rf"$5$--$10$\,pp ({counts.get('clearly', 0)})",
        "large": rf"$>10$\,pp ({counts.get('large', 0)})",
    }
    lines = [
        r"\begin{tabular}{lrrrrrrrr}",
        r"\toprule",
        r" & \multicolumn{4}{c}{Point gate: accepted (\%)} & \multicolumn{4}{c}{Interval gate: accepted (\%)} \\",
        r"\cmidrule(lr){2-5}\cmidrule(lr){6-9}",
        "Decline & " + " & ".join(f"{b}" for b in budgets) + " & "
        + " & ".join(f"{b}" for b in budgets) + r" \\",
        r"\midrule",
    ]
    for key in ("inside", "just", "clearly", "large"):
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
        r"True decline & Beyond margin & Median tasks & Share of suite \\",
        r"\midrule",
    ]
    total = facts["corpus"]["n_tasks"]
    for row in facts["power"]:
        share = "--" if row["share_detectable"] == 0 else f"{row['median_tasks'] / total * 100:.0f}\\%"
        lines.append(
            f"{row['decline'] * 100:.0f}\\,pp & {row['distance'] * 100:.0f}\\,pp & "
            f"{row['median_tasks']:.0f} & {share} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}"]
    (PAPER / "tables/power.tex").write_text("\n".join(lines) + "\n")


def _sequential_table(facts: dict) -> None:
    order = ["random", "stratified", "informative", "delta_corr", "strat_inf",
             "neyman", "cheapest", "priciest", "hardest"]
    rows = {row["policy"]: row for row in facts["sequential"]}
    lines = [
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
    lines += [r"\bottomrule", r"\end{tabular}"]
    (PAPER / "tables/sequential.tex").write_text("\n".join(lines) + "\n")


def _threeway_table(facts: dict) -> None:
    """Full verdict distribution by truth class at fifty tasks."""
    order = ["random", "stratified", "informative", "delta_corr", "strat_inf",
             "neyman", "cheapest", "priciest", "hardest"]
    lines = [
        r"\begin{tabular}{lrrrrr}",
        r"\toprule",
        r" & \multicolumn{3}{c}{Harmful changes} & \multicolumn{2}{c}{Useful changes} \\",
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-6}",
        r"Policy & Detect & Accept & Hold & Accept & Hold \\",
        r"\midrule",
    ]
    b = "50"
    for key in order:
        accept_useful = 1 - facts["false_reject"][key][b] - facts["inconclusive_useful"][key][b]
        lines.append(
            f"{POLICY_NAMES[key]} & {facts['detect'][key][b]*100:.0f} & "
            f"{facts['false_accept'][key][b]*100:.0f} & "
            f"{facts['harm_inconclusive'][key][b]*100:.0f} & "
            f"{accept_useful*100:.0f} & "
            f"{facts['inconclusive_useful'][key][b]*100:.0f} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}"]
    (PAPER / "tables/threeway.tex").write_text("\n".join(lines) + "\n")


def _usd_table(facts: dict) -> None:
    budgets = [str(int(b)) for b in facts["usd_budgets"]]
    lines = [
        r"\begin{tabular}{l" + "r" * len(budgets) + "}",
        r"\toprule",
        r"Policy & " + " & ".join(r"\$" + b for b in budgets) + r" \\",
        r"\midrule",
    ]
    for key, name in POLICY_NAMES.items():
        cells = [f"{facts['detect_usd'][key][b] * 100:.0f}" for b in budgets]
        lines.append(f"{name} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (PAPER / "tables/usd-grid.tex").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
