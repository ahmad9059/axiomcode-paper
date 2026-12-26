#!/usr/bin/env python3
"""Emit LaTeX macros and the core result tables from facts.json.

The manuscript does not hard-code measured numbers: it uses the macros written
here, and every table is generated, so a re-run of the pipeline updates the
paper. Hypothesis verdicts are computed in ``05_extended.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parent / "data/results"
PAPER = ROOT.parent / "paper"
TABLES = PAPER / "tables"

NAMES = {
    "random": "Random",
    "stratified": "Stratified random",
    "cheapest": "Cheapest first",
    "priciest": "Priciest first",
    "hardest": "Hardest first",
    "informative": "Sensitivity-ranked",
    "delta_corr": "Abs. correlation",
    "strat_inf": "Stratified + sensitive",
    "cost_weighted": "Cost-weighted",
}
ORDER = ["random", "stratified", "cost_weighted", "informative", "delta_corr",
         "strat_inf", "cheapest", "priciest", "hardest"]


def pct(x: float) -> str:
    return f"{x * 100:.0f}"


def money(x: float) -> str:
    return f"{x:.0f}"


def signed(x: float) -> str:
    """Percentage-point difference with a typeset sign (math minus)."""
    value = int(round(x * 100))
    return f"$-${abs(value)}" if value < 0 else f"+{value}"


def main() -> int:
    facts = json.loads((DATA / "facts.json").read_text())
    ext = json.loads((DATA / "extended.json").read_text())
    c = facts["corpus"]
    flow = c["flow"]
    T = facts["tasks"]["ci"]
    P = facts["tasks"]["point"]
    U = facts["usd"]
    seq = {(r["policy"], r["threshold"]): r for r in facts["sequential"]}
    lite = facts["lite"]
    strata = pd.DataFrame(facts["strata_random"])

    def band(rule, name, budget, metric):
        row = strata[(strata.rule == rule) & (strata.band == name) & (strata.budget == budget)]
        return float(row[metric].iloc[0])

    def contrast(policy, budget, family="contrasts_correct"):
        return next(r for r in facts[family] if r["a"] == policy and int(r["budget"]) == budget)

    power = {round(r["decline"], 3): r for r in facts["power"]}
    m = {}

    # Corpus and selection flow.
    m.update({
        "NumDirs": flow["directories"], "NumLoaded": flow["loaded"],
        "NumNoResults": flow["no_results"], "NumTooFew": flow["too_few_resolved"],
        "NumOutsideWindow": flow["outside_resolve_window"], "NumEligible": flow["eligible"],
        "NumMissingModel": flow["missing_model"], "NumNamed": flow["named"],
        "NumModelStrings": flow["model_strings"], "NumSingletons": flow["singletons"],
        "NumPairableGroups": flow["repeated_groups"],
        "NumPairableSystems": flow["systems_in_repeated_groups"],
        "NumLargestGroup": flow["largest_group"],
        "NumLargestGroupPairs": c["largest_group_pairs"],
        "NumSystems": flow["loaded"],
        "NumTasks": c["n_tasks"], "NumRepos": c["n_repos"],
        "NumPairs": c["n_pairs"], "NumModels": c["n_models"],
        "NumHarmful": c["n_harmful"], "NumUseful": c["n_useful"], "NumNeutral": c["n_neutral"],
        "NumHarmfulStrict": c["n_harmful_strict"], "NumAtMargin": c["n_at_margin"],
        "NumGroupsHarmful": c["n_groups_harmful"],
        "NumBandJust": c["band_counts"].get("just", 0),
        "NumBandInside": c["band_counts"].get("inside", 0),
        "NumBandClearly": c["band_counts"].get("clearly", 0),
        "NumBandLarge": c["band_counts"].get("large", 0),
        "LargestRepoSharePct": pct(c["largest_repo_share"]),
        "MedianAbsDeltaPp": f"{c['median_abs_delta'] * 100:.1f}",
        "HarmMinPp": f"{c['harm_min'] * 100:.1f}", "HarmMaxPp": f"{c['harm_max'] * 100:.1f}",
        "HarmMedianPp": f"{c['harm_median'] * 100:.1f}",
        "FlipRatePct": pct(c["mean_flip_rate"]),
        "TaskCostMedian": f"{c['cost_median_usd']:.2f}", "TaskCostMean": f"{c['cost_mean_usd']:.2f}",
        "TaskCostPctNinety": f"{c['cost_p90_usd']:.2f}", "TaskCostMax": f"{c['cost_max_usd']:.2f}",
        "FullSuiteCost": money(c["full_suite_cost_usd"]),
        "CostSensitivityRho": f"{c['cost_sensitivity_spearman']:.2f}",
        "CheapSensitivityPct": pct(c["sensitivity_cheapest100"]),
        "PriceySensitivityPct": pct(c["sensitivity_priciest100"]),
        "ArchiveCommit": c["archive_commit"][:7],
        "NumSystemsWithCost": c["n_systems_with_cost"],
        "NumFindingFitConfigs": 66, "NumMinResolvePct": 15, "NumMaxResolvePct": 95,
        "NumReps": facts["run_meta"]["reps"],
        "NumSeqCap": facts["run_meta"]["sequential_cap"],
        "NumLooks": facts["run_meta"]["sequential_cap"] // facts["run_meta"]["sequential_batch"],
    })

    # Fixed budgets, interval gate.
    for p, key in (("random", "Random"), ("delta_corr", "Delta"), ("informative", "Sens"),
                   ("strat_inf", "StratSens"), ("cost_weighted", "CostW"), ("cheapest", "Cheap"),
                   ("hardest", "Hard"), ("stratified", "Strat")):
        for b, word in (("25", "TwentyFive"), ("50", "Fifty"), ("100", "Hundred"),
                        ("200", "TwoHundred"), ("400", "FourHundred")):
            m[f"Det{key}{word}"] = pct(T["detect"][p][b])
            m[f"Correct{key}{word}"] = pct(T["correct"][p][b])
            m[f"Cov{key}{word}"] = pct(T["coverage"][p][b])
            m[f"Cost{key}{word}"] = money(T["cost_all"][p][b])
        m[f"Ratio{key}Fifty"] = f"{T['ratio_harmful'][p]['50']:.1f}"
        m[f"Ratio{key}TwoHundred"] = f"{T['ratio_harmful'][p]['200']:.1f}"
        m[f"TolAlarm{key}Fifty"] = pct(T["tolerated_alarm"][p]["50"])
        m[f"TolAlarm{key}TwoHundred"] = pct(T["tolerated_alarm"][p]["200"])
        m[f"UsefulHold{key}Fifty"] = pct(T["useful_hold"][p]["50"])
        m[f"UsefulHold{key}Hundred"] = pct(T["useful_hold"][p]["100"])
        m[f"HarmHold{key}Fifty"] = pct(T["harm_hold"][p]["50"])
        m[f"FA{key}Fifty"] = pct(T["false_accept"][p]["50"])

    ranked = ["informative", "delta_corr", "strat_inf"]
    covs = [T["coverage"][p][b] for p in ranked for b in ("50", "100", "200")]
    ratios = [T["ratio_harmful"][p]["50"] for p in ranked]
    fa_ci = T["false_accept"]["random"].values()
    cov_rand = T["coverage"]["random"].values()
    m.update({
        "RankedCovMin": pct(min(covs)), "RankedCovMax": pct(max(covs)),
        "RankedRatioMin": f"{min(ratios):.1f}", "RankedRatioMax": f"{max(ratios):.1f}",
        "RandomCovMin": f"{min(cov_rand) * 100:.1f}", "RandomCovMax": f"{max(cov_rand) * 100:.1f}",
        "RandomFAMax": f"{max(fa_ci) * 100:.1f}",
        "BestDetFifty": pct(max(T["detect"][p]["50"] for p in T["detect"])),
        "BestDetFourHundred": pct(max(T["detect"][p]["400"] for p in T["detect"])),
    })

    # Point gate under random sampling.
    for b, word in (("25", "TwentyFive"), ("50", "Fifty"), ("100", "Hundred"),
                    ("200", "TwoHundred"), ("400", "FourHundred")):
        m[f"PointFARandom{word}"] = pct(P["false_accept"]["random"][b])
        m[f"PointTolRandom{word}"] = pct(P["tolerated_alarm"]["random"][b])

    # Decline bands under random sampling.
    for rule, rkey in (("point", "Point"), ("ci", "CI")):
        for name, bkey in (("inside", "Inside"), ("just", "Just"), ("clearly", "Clearly"), ("large", "Large")):
            for b, word in ((50, "Fifty"), (200, "TwoHundred"), (400, "FourHundred")):
                m[f"{rkey}{bkey}Acc{word}"] = pct(band(rule, name, b, "accept"))
                m[f"{rkey}{bkey}Rej{word}"] = pct(band(rule, name, b, "reject"))

    # Group-level contrasts.
    def pfmt(value):
        return "<0.001" if value < 0.001 else f"{value:.2f}"

    for p, key in (("delta_corr", "Delta"), ("informative", "Sens"), ("strat_inf", "StratSens"),
                   ("cost_weighted", "CostW"), ("cheapest", "Cheap"), ("hardest", "Hard")):
        for b, word in ((50, "Fifty"), (100, "Hundred"), (200, "TwoHundred")):
            ct = contrast(p, b)
            m[f"Diff{key}{word}"] = signed(ct["group_diff"])
            m[f"P{key}{word}"] = pfmt(ct["p"])
            m[f"PHolm{key}{word}"] = pfmt(ct["p_holm"])
    sig = [r for r in facts["contrasts_correct"] if r["p_holm"] < 0.05]
    m["NumContrasts"] = len(facts["contrasts_correct"])
    m["NumSigContrasts"] = len(sig)
    m["NumGroupsAll"] = facts["contrasts_correct"][0]["n_groups"]

    # Sequential audits.
    matched_all = {(r["policy"], r["threshold"]): r for r in facts["seq_matched"]}
    matched = {p: r for (p, t), r in matched_all.items() if t == "bonferroni"}
    for p, key in (("random", "Random"), ("delta_corr", "Delta"), ("informative", "Sens")):
        for t, tkey in (("nominal", "Nom"), ("bonferroni", "Bonf")):
            r = seq[(p, t)]
            m[f"Seq{tkey}{key}Det"] = pct(r["detect"])
            m[f"Seq{tkey}{key}FA"] = pct(r["false_accept"])
            m[f"Seq{tkey}{key}TasksAll"] = money(r["tasks_all"])
            m[f"Seq{tkey}{key}TasksHarm"] = money(r["tasks_harmful"])
            m[f"Seq{tkey}{key}CostAll"] = money(r["cost_all"])
            m[f"Seq{tkey}{key}CostHarm"] = money(r["cost_harmful"])
        mt = matched[p]
        m[f"Match{key}Budget"] = mt["fixed_budget"]
        m[f"Match{key}Det"] = pct(mt["fixed_detect"])
        m[f"Match{key}Cost"] = money(mt["fixed_cost_all"])
        m[f"Match{key}FA"] = pct(mt["fixed_false_accept"])
        m[f"Match{key}SavePct"] = pct(1 - mt["seq_cost_all"] / mt["fixed_cost_all"])
        m[f"Match{key}SaveHarmPct"] = pct(1 - mt["seq_cost_harmful"] / mt["fixed_cost_all"])

    # Random sampling: matched fixed audit from the exact detection curve.
    ex = facts["seq_matched_random_exact"]
    for threshold, key in (("bonferroni", "Exact"), ("bonferroni50", "ExactFifty")):
        e = ex[threshold]
        m[f"Match{key}Budget"] = e["fixed_budget"]
        m[f"Match{key}Det"] = pct(e["fixed_detect"])
        m[f"Match{key}Cost"] = money(e["fixed_cost"])
        m[f"Match{key}SavePct"] = pct(1 - e["seq_cost_all"] / e["fixed_cost"])
        m[f"Match{key}SaveHarmPct"] = pct(1 - e["seq_cost_harmful"] / e["fixed_cost"])

    # Post-hoc schedule: look every 50 tasks (8 looks, Bonferroni z = 2.73).
    r50 = seq[("random", "bonferroni50")]
    m.update({
        "SeqFiftyRandomDet": pct(r50["detect"]),
        "SeqFiftyRandomFA": f"{r50['false_accept'] * 100:.1f}",
        "SeqFiftyRandomTasksAll": money(r50["tasks_all"]),
        "SeqFiftyRandomTasksHarm": money(r50["tasks_harmful"]),
        "SeqFiftyRandomCostAll": money(r50["cost_all"]),
        "SeqFiftyRandomCostHarm": money(r50["cost_harmful"]),
    })
    # Exact sequential false acceptance needs a decimal; it is not zero.
    m["SeqBonfRandomFAOne"] = f"{seq[('random', 'bonferroni')]['false_accept'] * 100:.1f}"
    m["SeqNomRandomFAOne"] = f"{seq[('random', 'nominal')]['false_accept'] * 100:.1f}"
    m["MatchExactFA"] = f"{ex['bonferroni']['fixed_false_accept'] * 100:.1f}"

    # Without the finite-population correction (random sampling, exact).
    nofpc = facts["nofpc"]["detect"]
    m.update({
        "NoFpcFifty": pct(nofpc["50"]), "NoFpcTwoHundred": pct(nofpc["200"]),
        "NoFpcFourHundred": pct(nofpc["400"]),
        "NoFpcFAMax": pct(max(facts["nofpc"]["false_accept"].values())),
    })

    # Repository-level declines against a shuffled null.
    mk = facts["masking"]
    m.update({
        "MaskObserved": mk["observed"], "MaskNonNeg": mk["n_nonnegative"],
        "MaskNullMean": f"{mk['null_mean']:.0f}", "MaskNullLo": f"{mk['null_lo']:.0f}",
        "MaskNullHi": f"{mk['null_hi']:.0f}", "MaskP": f"{mk['p']:.3f}",
        "MaskSmall": mk["one_or_two_tasks"],
    })

    # Detection-only contrasts (harmful comparisons, fewer groups).
    det_rows = facts["contrasts_detect"]
    m["DetContrastGroups"] = det_rows[0]["n_groups"]
    m["DetContrastMinHolm"] = f"{min(r['p_holm'] for r in det_rows):.2f}"
    for p, key in (("informative", "Sens"), ("delta_corr", "Delta")):
        for b, word in ((50, "Fifty"), (200, "TwoHundred")):
            row = next(r for r in det_rows if r["a"] == p and int(r["budget"]) == b)
            m[f"DetDiff{key}{word}"] = signed(row["group_diff"])

    # Point-gate false alarms on all neutral comparisons (random sampling, exact).
    m["PointNeutralRandomFifty"] = pct(P["neutral_alarm"]["random"]["50"])

    # Projection.
    for d, key in ((0.03, "Three"), (0.04, "Four"), (0.05, "Five"), (0.08, "Eight"),
                   (0.10, "Ten"), (0.15, "Fifteen")):
        m[f"Power{key}Pp"] = money(power[d]["median_tasks"])

    # Dollar budgets.
    for p, key in (("random", "Random"), ("cost_weighted", "CostW"), ("informative", "Sens"),
                   ("delta_corr", "Delta"), ("cheapest", "Cheap")):
        for b, word in (("10", "Ten"), ("50", "Fifty"), ("100", "Hundred")):
            m[f"Usd{key}{word}"] = pct(U["detect"][p][b])
            m[f"UsdTasks{key}{word}"] = money(U["tasks_all"][p][b])

    # Masking.
    gh = facts["group_harm"]
    m.update({
        "MaskedCount": gh["n_masked"], "NonNegCount": gh["n_nonnegative"],
        "MaskedSharePct": pct(gh["n_masked"] / gh["n_nonnegative"]),
        "MaskedMedianPp": f"{abs(gh['median_worst_repo_delta_masked']) * 100:.0f}",
    })

    # Strict population.
    s = facts["strict"]
    m.update({
        "StrictDeltaFifty": pct(s["delta_corr@50"]), "StrictDeltaTwoHundred": pct(s["delta_corr@200"]),
        "StrictRandomFifty": pct(s["random@50"]), "StrictRandomTwoHundred": pct(s["random@200"]),
    })

    # Typical per-task standard deviation of the paired difference, and the
    # resulting standard error of a 50-task random audit.
    pairs = pd.read_csv(ROOT.parent / "data/corpus/pairs.csv")
    flip = (pairs.n_gain + pairs.n_loss) / pairs.n_tasks
    sd = float(((flip - pairs.delta_true ** 2).clip(lower=0)).mean() ** 0.5)
    population = int(pairs.n_tasks.iloc[0])
    se50 = sd / 50 ** 0.5 * ((population - 50) / (population - 1)) ** 0.5
    m.update({"PairedSd": f"{sd:.2f}", "SeFiftyPp": f"{se50 * 100:.0f}",
              "SeFiftyMarginRatio": f"{se50 / 0.02:.0f}"})

    # Per-model-group spread at fifty tasks.
    per_model = pd.DataFrame(ext["per_model"])
    def group_rate(model: str, policy: str, budget: int) -> str:
        row = per_model[(per_model.model == model) & (per_model.policy == policy)
                        & (per_model.budget == budget)]
        return pct(float(row.detect.iloc[0]))
    m.update({
        "GroupSonnetFourDelta": group_rate("claude-4-sonnet-20250514", "delta_corr", 50),
        "GroupSonnetFourRandom": group_rate("claude-4-sonnet-20250514", "random", 50),
        "GroupThreeFiveDelta": group_rate("claude-3-5-sonnet-20241022", "delta_corr", 50),
        "GroupThreeFiveRandom": group_rate("claude-3-5-sonnet-20241022", "random", 50),
        "GroupThreeFiveN": int(per_model[per_model.model == "claude-3-5-sonnet-20241022"].n.iloc[0]),
        "GroupSonnetFourN": int(per_model[per_model.model == "claude-4-sonnet-20250514"].n.iloc[0]),
    })

    # Margin sweep ranges for random sampling.
    sweep = pd.DataFrame(ext["margin_sweep"])
    rand = sweep[sweep.policy == "random"]
    for b, word in ((50, "Fifty"), (200, "TwoHundred")):
        values = rand[rand.budget == b].detect
        m[f"MarginRandom{word}Min"] = pct(float(values.min()))
        m[f"MarginRandom{word}Max"] = pct(float(values.max()))

    # Robustness.
    m.update({
        "TransferRho": f"{ext['transfer_mean']:.2f}",
        "TransferMin": f"{ext['transfer_min']:.2f}",
        "TransferMax": f"{ext['transfer_max']:.2f}",
        "TransferLargest": f"{ext['transfer_largest_vs_rest']:.2f}",
    })

    # Lite.
    lf = lite["flow"]
    m.update({
        "NumLitePairs": lite["n_pairs"], "NumLiteHarmful": lite["n_harmful"],
        "NumLiteTasks": lite["n_tasks"], "NumLiteGroups": lite["n_groups"],
        "NumLiteGroupsHarmful": lite["n_groups_harmful"],
        "NumLiteNamed": lf["named"],
        "LiteDetRandomFifty": pct(lite["detect"]["random"]["50"]),
        "LiteDetRandomTwoHundred": pct(lite["detect"]["random"]["200"]),
        "LiteDetDeltaFifty": pct(lite["detect"]["delta_corr"]["50"]),
        "LiteDetSensFifty": pct(lite["detect"]["informative"]["50"]),
        "LiteDetDeltaTwoHundred": pct(lite["detect"]["delta_corr"]["200"]),
        "LiteCovRandomMin": pct(min(lite["coverage"]["random"][b] for b in ("25", "50", "100", "200"))),
        "LiteCovRandomMax": pct(max(lite["coverage"]["random"][b] for b in ("25", "50", "100", "200"))),
        "LiteCovSensMin": pct(min(lite["coverage"]["informative"][b] for b in ("25", "50", "100", "200"))),
        "LiteSigContrasts": sum(1 for r in lite["contrasts_correct"] if r["p_holm"] < 0.05),
        "LiteNumContrasts": len(lite["contrasts_correct"]),
    })

    valid = seq[("random", "boundary")]
    gate = json.loads((DATA / "gate.json").read_text())
    calibrated = json.loads((DATA / "calibration.json").read_text())["exact_wald"]
    curve = pd.read_csv(DATA / "boundary_fixed.csv")
    earlier = curve[curve.budget < gate["fixed"]["tasks"]]
    best = earlier.loc[earlier.reject.idxmax()]
    m.update({
        "SmallerBudget": int(best.budget),
        "SmallerDetection": f"{100*best.reject:.2f}",
        "LiteSensCovSmall": pct(lite["coverage"]["informative"]["50"]),
        "LiteSensCovLarge": pct(lite["coverage"]["informative"]["200"]),
        **alternative_numbers(facts),
        "ExactWaldDet": f"{100*calibrated['harmful']['reject']:.2f}",
        "ExactWaldFA": f"{100*calibrated['harmful']['accept']:.2f}",
        "ExactWaldHold": pct(calibrated["neutral"]["hold"]),
        "ExactWaldNeutral": money(calibrated["neutral"]["completed_tasks"]),
        "ExactWaldUseful": money(calibrated["useful"]["n_tasks"]),
        "ExactWaldHarm": money(calibrated["harmful"]["n_tasks"]),
        "ExactWaldCompleted": money(calibrated["harmful"]["completed_tasks"]),
    })
    iid = json.loads((DATA / "iid.json").read_text())
    wald = seq[("random", "bonferroni50")]
    delta = next(r for r in det_rows if r["a"] == "delta_corr" and r["budget"] == 200)
    m.update({
        "DeltaLow": signed(delta["ci_lo"]), "DeltaHigh": signed(delta["ci_hi"]),
        "DeltaAdjusted": f"{delta['p_holm']:.2f}",
        "BoundExact": f"{100*valid['detect']:.2f}",
        "WaldExact": f"{100*wald['detect']:.2f}",
        "WaldAccept": f"{100*wald['false_accept']:.2f}",
        "WorstAccept": f"{100*gate['worst_accept']:.2f}",
        "WorstReject": f"{100*gate['worst_reject']:.2f}",
        "FixedMatch": gate["fixed"]["tasks"],
        "BoundarySaving": pct(1 - gate["primary"]["harmful"]["tasks"] / gate["fixed"]["tasks"]),
        "ExcludedPrices": c["reporters"] - int(m["NumSystemsWithCost"]),
        "FixedMatchDet": f"{100*gate['fixed']['detection']:.2f}",
        "FixedMatchCost": money(gate["fixed"]["cost"]),
        "ReverseHarm": gate["reverse"]["harmful"]["n"],
        "ReverseDet": pct(gate["reverse"]["harmful"]["reject"]),
        "ReverseAccept": f"{100*gate['reverse']['harmful']['accept']:.2f}",
        "IidDetect": pct(iid["harmful"]["reject"]),
        "IidHold": pct(iid["neutral"]["hold"]),
        "IidTasks": money(iid["harmful"]["tasks"]),
    })
    for label in ("neutral", "harmful", "useful"):
        part = gate["primary"][label]
        for field, suffix in (("tasks", "Tasks"), ("completed_tasks", "Complete"),
                              ("completed_cost", "Price")):
            m[label.title()+suffix] = money(part[field])
    lines = ["flip wald boundary"] + [
        f"{r['flip_pct']} {100*r['wald']:.6f} {100*r['boundary']:.6f}"
        for r in gate["flip_curve"]]
    (PAPER / "figures/data/flip.csv").write_text("\n".join(lines)+"\n")
    sparse = facts["sparse_accept"]
    m.update({
        "PriceReporters": c["reporters"], "SameAgent": c["same_agent"],
        "SameAgentHarm": c["same_agent_harm"], "SameDay": c["same_day"],
        "LiteImputed": lite["cost_imputed"], "LiteShared": lite["shared_ids"],
        "SparseFine": f"{100*sparse['bonferroni']:.2f}",
        "SparseCoarse": f"{100*sparse['bonferroni50']:.2f}",
        "SparseBound": f"{100*sparse['boundary']:.2f}",
        "BoundDet": pct(valid["detect"]), "BoundTasks": money(valid["tasks_all"]),
        "BoundCost": money(valid["cost_all"]), "BoundHarm": money(valid["tasks_harmful"]),
        "BoundAccept": f"{100*valid['false_accept']:.2f}",
        "BoundUsefulHold": f"{100*valid['useful_hold']:.2f}",
        "BoundFixedSmall": pct(seq[("random", "boundary200")]["detect"]),
        "BoundFixedLarge": pct(seq[("random", "boundary400")]["detect"]),
        "CompletionCost": money(facts["completion"]["cost"]),
        "CompletionHarm": money(facts["completion"]["harm_cost"]),
        "CompletionDetect": f"{100*facts['completion']['detect']:.2f}",
        "CompletionHold": pct(facts["completion"]["hold"]),
        "BoundNeutralHold": pct(valid["neutral_hold"]),
        "BoundCorrect": pct(valid["correct"]),
        "FixedCorrect": pct(ex["bonferroni"]["fixed_correct"]),
        "SeqCorrect": pct(ex["bonferroni"]["seq_correct"]),
        "FixedUsefulHold": pct(ex["bonferroni"]["fixed_useful_hold"]),
        "SeqUsefulHold": pct(ex["bonferroni"]["seq_useful_hold"]),
    })
    checks = ext["stress"]
    for row in ext["power_check"]:
        if row["decline"] == 0.03:
            key = {"one_way": "Sparse", "typical": "Typical", "high": "High"}[row["scenario"]]
            m["Projected"+key] = f"{100*row['detection']:.2f}"
    outside = checks["outside_largest"]
    m["OutsideHarm"] = outside["n"]
    m["OutsideRandom"] = pct(outside["detection"]["random"])
    m["OutsideSens"] = pct(outside["detection"]["informative"])
    for key, name in (("earlier", "Past"), ("outside_model", "Disjoint")):
        result = checks[key]
        m[name+"Pairs"] = result["n"]
        m[name+"Harm"] = result["harmful"]
        m[name+"Random"] = pct(result["random"])
        m[name+"Sens"] = pct(result["detection"]["informative"])
        m[name+"Delta"] = f"{100*result['detection']['delta_corr']:.1f}"
    m["BeyondDet"] = pct(checks["strictly_beyond"]["detection"]["random"])
    m["AtDet"] = pct(checks["at_margin"]["detection"]["random"])
    lines = ["% Generated by scripts/04_numbers.py -- do not edit by hand.", ""]
    lines += [f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in m.items()]
    (PAPER / "preamble/numbers.tex").write_text("\n".join(lines) + "\n")

    _policy_grid(facts)
    _strata_table(strata)
    _sequential_table(facts)
    _guarantee_table()
    _cutoff_table(facts)
    _usd_table(facts)
    _threeway_table(facts)
    _lite_table(facts)
    print(f"wrote {len(m)} macros and tables")
    return 0


def _policy_grid(facts: dict) -> None:
    T = facts["tasks"]["ci"]
    lines = [
        r"\begin{tabular}{l rrrr r rr rr r}",
        r"\toprule",
        r" & \multicolumn{4}{c}{Harmful rejected (\%)} & FA (\%) & \multicolumn{2}{c}{Correct (\%)}"
        r" & \multicolumn{2}{c}{Coverage (\%)} & Inflation \\",
        r"\cmidrule(lr){2-5}\cmidrule(lr){6-6}\cmidrule(lr){7-8}\cmidrule(lr){9-10}\cmidrule(lr){11-11}",
        r"Policy & 25 & 50 & 100 & 200 & 50 & 50 & 200 & 50 & 200 & 50 \\",
        r"\midrule",
    ]
    for key in ORDER:
        cells = [pct(T["detect"][key][b]) for b in ("25", "50", "100", "200")]
        cells.append(pct(T["false_accept"][key]["50"]))
        cells += [pct(T["correct"][key][b]) for b in ("50", "200")]
        cells += [pct(T["coverage"][key][b]) for b in ("50", "200")]
        ratio = T["ratio_harmful"][key]["50"]
        cells.append(f"{ratio:.1f}$\\times$")
        lines.append(f"{NAMES[key]} & " + " & ".join(cells) + r" \\")
        if key == "stratified":
            lines.append(r"\midrule")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "policy-grid.tex").write_text("\n".join(lines) + "\n")


def _strata_table(strata: pd.DataFrame) -> None:
    labels = {"inside": r"$<2$\,pp (tolerated)", "just": r"2--5\,pp",
              "clearly": r"5--10\,pp", "large": r"$\ge 10$\,pp"}
    counts = strata[strata.budget == 50].drop_duplicates("band").set_index("band")["n_cases"]
    lines = [
        r"\begin{tabular}{lrrrrrr}",
        r"\toprule",
        r" & \multicolumn{3}{c}{Point gate} & \multicolumn{3}{c}{Interval gate} \\",
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}",
        r"Decline ($n$) & 50 & 200 & 400 & 50 & 200 & 400 \\",
        r"\midrule",
        r"\multicolumn{7}{l}{\emph{Accepted (\%)}} \\",
    ]
    for metric in ("accept", "reject"):
        if metric == "reject":
            lines.append(r"\multicolumn{7}{l}{\emph{Rejected (\%)}} \\")
        for name in ("inside", "just", "clearly", "large"):
            cells = []
            for rule in ("point", "ci"):
                for b in (50, 200, 400):
                    row = strata[(strata.rule == rule) & (strata.band == name) & (strata.budget == b)]
                    cells.append(pct(float(row[metric].iloc[0])))
            lines.append(f"{labels[name]} ({int(counts[name])}) & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "strata.tex").write_text("\n".join(lines) + "\n")


def alternative_numbers(facts: dict) -> dict:
    alt = json.loads((DATA / "alternatives.json").read_text())
    rules = alt["rules"]
    out = {
        "CrossAccept": f"{100*alt['score_r']['accept']['union_worst']:.2f}",
        "CrossReject": f"{100*alt['score_r']['reject']['union_worst']:.2f}",
        "CrossWaldAccept": f"{100*alt['wald']['accept']['union_worst']:.2f}",
        "TailAccept": str(alt["score_r"]["accept"]["denominator"]),
        "TailReject": str(alt["score_r"]["reject"]["denominator"]),
        "TailWaldAccept": str(alt["wald"]["accept"]["denominator"]),
        "TailWaldReject": str(alt["wald"]["reject"]["denominator"]),
        "BetBatch": money(rules["bet_horizon"]["all"]["batch_tasks"]),
    }
    for name, rule in (("Joint", "joint_score_r"), ("JointWald", "joint_wald"), ("Bet", "bet_horizon")):
        c = rules[rule]
        out |= {f"{name}Det": f"{100*c['harmful']['reject']:.2f}",
                f"{name}FA": f"{100*c['harmful']['accept']:.2f}",
                f"{name}Hold": pct(c["neutral"]["hold"]),
                f"{name}Tasks": money(c["all"]["n_tasks"])}
    seq = {(r["policy"], r["threshold"]): r for r in facts["sequential"]}
    for name, policy in (("Cheap", "cheapest"), ("Hard", "hardest"), ("Pricey", "priciest")):
        out[f"SeqFifty{name}FA"] = f"{100*seq[policy, 'bonferroni50']['false_accept']:.1f}"
    return out


def _guarantee_table() -> None:
    exact = json.loads((DATA / "calibration.json").read_text())
    rules = json.loads((DATA / "alternatives.json").read_text())["rules"]
    rows = [("Boundary gate ($R$, tails $1/320$)", exact["boundary"], "n_tasks"),
            ("Exact Wald, tails $1/320$", exact["exact_wald"], "n_tasks"),
            ("$R$, schedule-wide tails", rules["joint_score_r"], "n_tasks"),
            ("Exact Wald, schedule-wide tails", rules["joint_wald"], "n_tasks"),
            ("Betting, batches of 50", rules["bet_horizon"], "batch_tasks"),
            ("Betting, every task", rules["bet_horizon"], "n_tasks"),
            (f"$R$, one look at {rules['fixed']['all']['n_tasks']:.0f}", rules["fixed"], "n_tasks")]
    lines = [r"\begin{tabular}{@{}l rr r rrrr@{}}", r"\toprule",
             r" & \multicolumn{2}{c}{Harmful (\%)} & Neutral & \multicolumn{4}{c}{Mean tasks} \\",
             r"\cmidrule(lr){2-3}\cmidrule(lr){5-8}",
             r"Rule & Rej. & Acc. & held (\%) & harm. & useful & neut. & all \\", r"\midrule"]
    for title, c, key in rows:
        h = c["harmful"]
        lines.append(f"{title} & {100*h['reject']:.2f} & {100*h['accept']:.2f} & {pct(c['neutral']['hold'])} & "
                     + " & ".join(money(c[k][key]) for k in ("harmful", "useful", "neutral", "all")) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "guarantee.tex").write_text("\n".join(lines) + "\n")


def _cutoff_table(facts: dict) -> None:
    alt = json.loads((DATA / "alternatives.json").read_text())["score_r"]["cutoffs"]
    lines = [r"\begin{tabular}{r rr rr}", r"\toprule",
             r" & \multicolumn{2}{c}{Boundary gate} & \multicolumn{2}{c}{Schedule-wide} \\",
             r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}",
             r"$k$ & Reject below & Accept above & Reject below & Accept above \\", r"\midrule"]
    for k, main in facts["boundary_cutoffs"].items():
        lines.append(f"{k} & " + " & ".join(f"${int(c)}$" for c in (*main, *alt[k])) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "cutoffs.tex").write_text("\n".join(lines) + "\n")


def _sequential_table(facts: dict) -> None:
    seq = {(r["policy"], r["threshold"]): r for r in facts["sequential"]}
    lines = [
        r"\begin{tabular}{l rr rr rr}",
        r"\toprule",
        r" & \multicolumn{2}{c}{Harmful (\%)} & \multicolumn{2}{c}{Mean tasks} & \multicolumn{2}{c}{Mean cost (\$)} \\",
        r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}",
        r"Policy & Rej. & Acc. & all & harm. & all & harm. \\",
        r"\midrule",
    ]
    for threshold, title in (("nominal", "Every 5 tasks, nominal ($z=1.96$)"),
                             ("bonferroni", "Every 5 tasks, Bonferroni over 80 looks ($z=3.42$)"),
                             ("bonferroni50", "Every 50 tasks, Bonferroni over 8 looks ($z=2.73$), post hoc")):
        lines.append(rf"\multicolumn{{7}}{{l}}{{\emph{{{title}}}}} \\")
        for key in ("random", "stratified", "cost_weighted", "informative", "delta_corr"):
            r = seq[(key, threshold)]
            lines.append(
                f"{NAMES[key]} & {pct(r['detect'])} & {r['false_accept'] * 100:.1f} & "
                f"{money(r['tasks_all'])} & {money(r['tasks_harmful'])} & "
                f"{money(r['cost_all'])} & {money(r['cost_harmful'])} \\\\"
            )
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "sequential.tex").write_text("\n".join(lines) + "\n")


def _usd_table(facts: dict) -> None:
    U = facts["usd"]
    budgets = [str(b) for b in facts["usd_budgets"]]
    lines = [
        r"\begin{tabular}{l" + "r" * len(budgets) + "}",
        r"\toprule",
        r"Policy & " + " & ".join(r"\$" + b for b in budgets) + r" \\",
        r"\midrule",
    ]
    for key in ORDER:
        cells = [pct(U["detect"][key][b]) for b in budgets]
        lines.append(f"{NAMES[key]} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "usd-grid.tex").write_text("\n".join(lines) + "\n")


def _threeway_table(facts: dict) -> None:
    T = facts["tasks"]["ci"]
    lines = [
        r"\begin{tabular}{lrrrrrr}",
        r"\toprule",
        r" & \multicolumn{3}{c}{Harmful} & \multicolumn{3}{c}{Useful} \\",
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}",
        r"Policy & Rej. & Acc. & Hold & Rej. & Acc. & Hold \\",
        r"\midrule",
    ]
    for key in ORDER:
        lines.append(
            f"{NAMES[key]} & {pct(T['detect'][key]['50'])} & {pct(T['false_accept'][key]['50'])} & "
            f"{pct(T['harm_hold'][key]['50'])} & {pct(T['false_reject'][key]['50'])} & "
            f"{pct(T['useful_accept'][key]['50'])} & "
            f"{pct(T['useful_hold'][key]['50'])} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "threeway.tex").write_text("\n".join(lines) + "\n")


def _lite_table(facts: dict) -> None:
    L = facts["lite"]
    lines = [
        r"\begin{tabular}{lrrrrr}",
        r"\toprule",
        r" & \multicolumn{3}{c}{Harmful rejected (\%)} & \multicolumn{2}{c}{Coverage (\%)} \\",
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-6}",
        r"Policy & 50 & 100 & 200 & 50 & 200 \\",
        r"\midrule",
    ]
    for key in ("random", "stratified", "cost_weighted", "informative", "delta_corr", "cheapest"):
        cells = [pct(L["detect"][key][b]) for b in ("50", "100", "200")]
        cells += [pct(L["coverage"][key][b]) for b in ("50", "200")]
        lines.append(f"{NAMES[key]} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "lite.tex").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
