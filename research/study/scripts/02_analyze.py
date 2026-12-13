#!/usr/bin/env python3
"""Aggregate the replay into ``data/results/facts.json``.

Every measured number in the manuscript is generated from this file by
``04_numbers.py`` and the table writers, so prose cannot silently drift from
the results. Denominators are explicit: rates among harmful comparisons are
named ``*_harmful``; costs carry ``_all`` or ``_harmful``.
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

from harness_audit.decision import as_fraction  # noqa: E402
from harness_audit.boundary import critical_values  # noqa: E402
from harness_audit.runner import RunConfig, sequential_schedules  # noqa: E402
from harness_audit.analysis import (  # noqa: E402
    contrast,
    exact_random,
    exact_random_sequential,
    holm,
    label_frame,
    masking_null,
    per_pair,
    power_projection,
    strata,
    summarize,
    summarize_sequential,
)

DATA = ROOT.parent / "data"
RES = DATA / "results"
POLICIES = ["random", "stratified", "cheapest", "priciest", "hardest",
            "informative", "delta_corr", "strat_inf", "cost_weighted"]
MARGIN = 0.02
MARGIN_P, MARGIN_Q = as_fraction(MARGIN).numerator, as_fraction(MARGIN).denominator


def nested(summary: pd.DataFrame, rule: str, unit: str, metric: str) -> dict:
    sub = summary[(summary.rule == rule) & (summary.budget_unit == unit)]
    out: dict = {}
    for r in sub.itertuples():
        out.setdefault(r.policy, {})[str(int(r.budget))] = round(float(getattr(r, metric)), 6)
    return out


def corpus_facts(pairs, tasks, outcomes, labels, provenance) -> dict:
    harm = labels[labels.label == "harmful"].delta_true
    position = {s: i for i, s in enumerate(outcomes.columns)}
    matrix = outcomes.to_numpy(dtype=np.float32)
    base_cols = np.array([position[p] for p in pairs.base_id])
    cand_cols = np.array([position[p] for p in pairs.cand_id])
    sensitivity = np.abs(matrix[:, cand_cols] - matrix[:, base_cols]).mean(axis=1)
    tasks = tasks.set_index("instance_id").loc[outcomes.index]
    order = np.argsort(tasks.cost_median_usd.to_numpy())
    rho, pval = stats.spearmanr(tasks.cost_median_usd, sensitivity)
    groups_harmful = labels[labels.label == "harmful"].model.nunique()
    return {
        "flow": provenance["selection_flow"],
        "archive_commit": provenance["archive_commit"],
        "n_tasks": int(len(tasks)),
        "n_repos": int(tasks.repo.nunique()),
        "largest_repo_share": float(tasks.repo.value_counts(normalize=True).iloc[0]),
        "n_pairs": int(len(pairs)),
        "n_models": int(pairs.model.nunique()),
        "n_harmful": int((labels.label == "harmful").sum()),
        "n_useful": int((labels.label == "useful").sum()),
        "n_neutral": int((labels.label == "neutral").sum()),
        "n_harmful_strict": int((labels.label_strict == "harmful").sum()),
        "n_at_margin": int((pairs.net * MARGIN_Q == -MARGIN_P * pairs.n_tasks).sum()),
        "n_groups_harmful": int(groups_harmful),
        "largest_group_pairs": int(pairs.model.value_counts().iloc[0]),
        "band_counts": labels.band.value_counts().to_dict(),
        "median_abs_delta": float(pairs.delta_true.abs().median()),
        "harm_min": float(-harm.max()), "harm_max": float(-harm.min()),
        "harm_median": float(-harm.median()),
        "cost_median_usd": float(tasks.cost_median_usd.median()),
        "cost_mean_usd": float(tasks.cost_median_usd.mean()),
        "cost_p90_usd": float(tasks.cost_median_usd.quantile(0.9)),
        "cost_max_usd": float(tasks.cost_median_usd.max()),
        "full_suite_cost_usd": float(2 * tasks.cost_median_usd.sum()),
        "mean_flip_rate": float(((pairs.n_gain + pairs.n_loss) / pairs.n_tasks).mean()),
        "cost_sensitivity_spearman": float(rho),
        "cost_sensitivity_p": float(pval),
        "sensitivity_cheapest100": float(sensitivity[order[:100]].mean()),
        "sensitivity_priciest100": float(sensitivity[order[-100:]].mean()),
    }


def with_exact_random(pp, pairs, labels, tasks) -> pd.DataFrame:
    """Replace the Monte Carlo rows of random sampling at fixed task budgets with
    exact multivariate hypergeometric probabilities."""
    budgets = sorted(int(b) for b in pp[pp.budget_unit == "tasks"].budget.unique())
    cost = tasks.cost_median_usd.fillna(tasks.cost_median_usd.median())
    exact = exact_random(pairs, budgets, MARGIN).merge(labels, on="pair_id", how="left")
    exact["cost"] = 2.0 * exact.n_tasks * cost.mean()
    exact["correct"] = np.where(exact.label == "harmful", exact.reject, exact.accept)
    mask = (pp.policy == "random") & (pp.budget_unit == "tasks")
    return pd.concat([pp[~mask], exact[pp.columns]], ignore_index=True)


def contrast_family(pp, policies, budgets, metric, population) -> list[dict]:
    rows = [contrast(pp, p, "random", b, metric, population)
            for p in policies for b in budgets]
    adjusted = holm([r["p"] for r in rows])
    for r, p_adj in zip(rows, adjusted):
        r["p_holm"] = p_adj
    return rows


def main() -> int:
    pairs = pd.read_csv(DATA / "corpus/pairs.csv")
    tasks = pd.read_csv(DATA / "corpus/tasks.csv")
    systems = pd.read_csv(DATA / "corpus/systems.csv")
    outcomes = pd.read_parquet(DATA / "corpus/outcomes.parquet")
    provenance = json.loads((DATA / "corpus/provenance.json").read_text())
    run_meta = json.loads((RES / "run_meta.json").read_text())
    if run_meta["margin"] != MARGIN or provenance["margin"] != str(as_fraction(MARGIN)):
        raise ValueError("rebuild the paper corpus and replay at the 2 pp margin")
    runs = pd.read_parquet(RES / "runs_verified.parquet")
    seq = pd.read_parquet(RES / "seq_verified.parquet")
    group = pd.read_csv(RES / "group_harm.csv")

    labels = label_frame(pairs, MARGIN)
    # Random sampling at fixed budgets has an exact answer, so its Monte Carlo
    # rows are replaced; other policies keep the average over repetitions.
    pp = with_exact_random(per_pair(runs, labels), pairs, labels, tasks)
    budgets_k = sorted(int(b) for b in pp[pp.budget_unit == "tasks"].budget.unique())
    pp.to_parquet(RES / "per_pair_verified.parquet")
    summary = summarize(pp)
    summary.to_csv(RES / "summary_verified.csv", index=False)

    facts: dict = {"policies": POLICIES, "run_meta": run_meta}
    facts["corpus"] = corpus_facts(pairs, tasks, outcomes, labels, provenance)
    facts["corpus"]["n_systems_with_cost"] = int(tasks.n_cost_obs.min())
    facts["corpus"]["reporters"] = int(systems.reported_cost.sum())
    facts["corpus"]["same_agent"] = int((pairs.base_agent == pairs.cand_agent).sum())
    facts["corpus"]["same_agent_harm"] = int(((pairs.base_agent == pairs.cand_agent) & pairs.harmful).sum())
    facts["corpus"]["same_day"] = sum(r.base_id[:8] == r.cand_id[:8] for r in pairs.itertuples())
    facts["budgets"] = sorted(int(b) for b in summary[summary.budget_unit == "tasks"].budget.unique())
    facts["usd_budgets"] = sorted(int(b) for b in summary[summary.budget_unit == "usd"].budget.unique())

    metrics = ["detect", "false_accept", "harm_hold", "useful_accept", "false_reject",
               "useful_hold", "neutral_alarm", "tolerated_alarm", "correct", "coverage",
               "cost_all", "cost_harmful", "tasks_all", "bias_harmful", "ratio_harmful"]
    facts["tasks"] = {rule: {m: nested(summary, rule, "tasks", m) for m in metrics}
                      for rule in ("ci", "point")}
    facts["usd"] = {m: nested(summary, "ci", "usd", m)
                    for m in ("detect", "correct", "tasks_all", "coverage", "cost_all")}

    # Decline bands under random sampling.
    facts["strata_random"] = strata(pp, "random").to_dict(orient="records")

    # Group-level contrasts against random sampling.
    others = [p for p in POLICIES if p != "random"]
    facts["contrasts_correct"] = contrast_family(pp, others, (50, 100, 200), "correct", "all")
    facts["contrasts_detect"] = contrast_family(pp, others, (50, 100, 200), "reject", "harmful")

    # Sequential audits with explicit denominators. Random orderings have an
    # exact answer here too, so their Monte Carlo rows are replaced.
    task_cost = tasks.set_index("instance_id").loc[outcomes.index, "cost_median_usd"].to_numpy()
    schedules = sequential_schedules(RunConfig(), len(outcomes))
    coarse = schedules[-1][1]
    bounds = critical_values(len(outcomes), coarse)
    facts["boundary_cutoffs"] = bounds
    checks = [(name, looks, z, None) for name, looks, z in schedules]
    checks.append(("boundary", coarse, None, bounds))
    exact_seq = pd.concat([
        exact_random_sequential(outcomes, pairs, task_cost, looks, z, MARGIN, limits).assign(threshold=name)
        for name, looks, z, limits in checks
    ], ignore_index=True)
    for k in (200, 400):
        limits = critical_values(len(outcomes), [k])
        fixed_bound = exact_random_sequential(outcomes, pairs, task_cost, [k], None,
                                              MARGIN, limits)
        exact_seq = pd.concat([exact_seq, fixed_bound.assign(threshold=f"boundary{k}")],
                              ignore_index=True)
    complete = exact_seq[exact_seq.threshold == "boundary"].merge(labels, on="pair_id")
    harm = complete[complete.label == "harmful"]
    facts["completion"] = {
        "cost": float(complete.completion_cost.mean()),
        "harm_cost": float(harm.completion_cost.mean()),
        "detect": float((harm.reject + harm.hold).mean()),
        "hold": float(complete.hold.mean()),
    }
    exact_seq.to_csv(RES / "exact_sequential.csv", index=False)
    # Constructed boundary population, not a new archived comparison.
    sparse = pd.DataFrame({"a": [1]*10 + [0]*490, "b": [0]*500})
    case = pd.DataFrame([dict(pair_id="sparse", base_id="a", cand_id="b")])
    facts["sparse_accept"] = {
        name: float(exact_random_sequential(sparse, case, np.ones(500), looks, z,
                                            MARGIN, limits).accept.iloc[0])
        for name, looks, z, limits in checks
    }
    seq = seq.assign(reject=(seq.decision == "reject").astype(float),
                     accept=(seq.decision == "accept").astype(float),
                     hold=(seq.decision == "inconclusive").astype(float))
    seq = pd.concat([seq[seq.policy != "random"], exact_seq], ignore_index=True)
    seq_summary = summarize_sequential(seq, labels)
    seq_summary.to_csv(RES / "seq_summary_verified.csv", index=False)
    facts["sequential"] = seq_summary.round(6).to_dict(orient="records")

    # Matched comparison: each policy's Bonferroni sequential audit against its
    # own fixed-budget audit with at least the same detection.
    matched = []
    for threshold in ("bonferroni", "bonferroni50"):
        for policy in POLICIES:
            s = seq_summary[(seq_summary.policy == policy)
                            & (seq_summary.threshold == threshold)].iloc[0]
            fixed = summary[(summary.policy == policy) & (summary.rule == "ci")
                            & (summary.budget_unit == "tasks")].sort_values("budget")
            reach = fixed[fixed.detect >= s.detect - 1e-9]
            row = {"policy": policy, "threshold": threshold,
                   "seq_detect": float(s.detect), "seq_tasks_all": float(s.tasks_all),
                   "seq_cost_all": float(s.cost_all), "seq_cost_harmful": float(s.cost_harmful),
                   "seq_false_accept": float(s.false_accept)}
            if len(reach):
                f = reach.iloc[0]
                row.update({"fixed_budget": int(f.budget), "fixed_detect": float(f.detect),
                            "fixed_cost_all": float(f.cost_all),
                            "fixed_false_accept": float(f.false_accept)})
            matched.append(row)
    facts["seq_matched"] = matched

    # For random sampling the fixed-budget detection curve is exact at every
    # budget, so the matched fixed audit is found on a 5-task grid rather than
    # the coarse budget list.
    harmful_ids = set(labels[labels.label == "harmful"].pair_id)
    grid = list(range(5, int(0.8 * len(tasks)) + 1, 5))
    curve_rows = exact_random(pairs[pairs.pair_id.isin(harmful_ids)], grid, MARGIN)
    curve = curve_rows[curve_rows.rule == "ci"].groupby("budget").reject.mean()
    curve_fa = curve_rows[curve_rows.rule == "ci"].groupby("budget").accept.mean()
    mean_task_cost = float(tasks.cost_median_usd.mean())
    facts["random_curve"] = {str(int(k)): float(v) for k, v in curve.items()}
    exact_match = {}
    for threshold in ("bonferroni", "bonferroni50", "boundary"):
        s = seq_summary[(seq_summary.policy == "random")
                        & (seq_summary.threshold == threshold)].iloc[0]
        reach = curve[curve >= s.detect - 1e-9]
        k = int(reach.index.min()) if len(reach) else None
        match = exact_random(pairs, [k], MARGIN).merge(labels, on="pair_id")
        match = match[match.rule == "ci"]
        exact_match[threshold] = {
            "seq_correct": float(s.correct),
            "fixed_correct": float(np.where(match.label == "harmful", match.reject, match.accept).mean()),
            "fixed_useful_hold": float(match[match.label == "useful"].hold.mean()),
            "seq_useful_hold": float(s.useful_hold),
            "seq_detect": float(s.detect),
            "seq_cost_all": float(s.cost_all),
            "seq_cost_harmful": float(s.cost_harmful),
            "seq_tasks_all": float(s.tasks_all),
            "seq_tasks_harmful": float(s.tasks_harmful),
            "seq_false_accept": float(s.false_accept),
            "fixed_budget": k,
            "fixed_detect": float(curve.loc[k]) if k else None,
            "fixed_false_accept": float(curve_fa.loc[k]) if k else None,
            "fixed_cost": 2.0 * k * mean_task_cost if k else None,
        }
    facts["seq_matched_random_exact"] = exact_match

    # Sensitivity: the same random audits without the finite-population
    # correction, as a width sensitivity check only.
    nofpc = summarize(
        exact_random(pairs, budgets_k, MARGIN, fpc=False)
        .merge(labels, on="pair_id", how="left")
        .assign(cost=0.0, correct=lambda d: np.where(d.label == "harmful", d.reject, d.accept))
    )
    facts["nofpc"] = {
        metric: {str(int(r.budget)): float(getattr(r, metric))
                 for r in nofpc[nofpc.rule == "ci"].itertuples()}
        for metric in ("detect", "false_accept", "correct")
    }

    facts["masking"] = masking_null(outcomes, pairs, tasks, MARGIN)
    if facts["masking"]["observed"] != int(group.masked.sum()):
        raise ValueError("repository analyses disagree")

    # Projection under uniform random sampling.
    facts["power"] = power_projection(
        pairs, [0.025, 0.03, 0.04, 0.05, 0.08, 0.10, 0.15], MARGIN, len(tasks)
    ).round(4).to_dict(orient="records")

    facts["group_harm"] = {
        "n": int(len(group)),
        "n_nonnegative": int((pairs.net >= 0).sum()),
        "n_masked": int(group.masked.sum()),
        "median_worst_repo_delta_masked": float(group[group.masked].worst_repo_delta.median()),
        "most_common_repos": group[group.masked].worst_repo.value_counts().head(3).to_dict(),
    }

    # Stricter population: harmful and the bootstrap interval excludes zero.
    strict = pp[(pp.label_strict == "harmful") & (pp.rule == "ci") & (pp.budget_unit == "tasks")]
    facts["strict"] = {
        f"{p}@{b}": float(strict[(strict.policy == p) & (strict.budget == b)].reject.mean())
        for p in ("random", "informative", "delta_corr", "cost_weighted") for b in (50, 100, 200)
    }

    # Lite replication.
    pairs_l = pd.read_csv(DATA / "corpus_lite/pairs.csv")
    prov_l = json.loads((DATA / "corpus_lite/provenance.json").read_text())
    labels_l = label_frame(pairs_l, MARGIN)
    pp_l = with_exact_random(per_pair(pd.read_parquet(RES / "runs_lite.parquet"), labels_l),
                             pairs_l, labels_l, pd.read_csv(DATA / "corpus_lite/tasks.csv"))
    summary_l = summarize(pp_l)
    facts["lite"] = {
        "cost_imputed": int(pd.read_csv(DATA / "corpus_lite/tasks.csv").cost_imputed.sum()),
        "shared_ids": len((set(pairs.base_id) | set(pairs.cand_id)) &
                          (set(pairs_l.base_id) | set(pairs_l.cand_id))),
        "flow": prov_l["selection_flow"],
        "n_tasks": int(prov_l["n_instances"]),
        "n_pairs": int(len(pairs_l)),
        "n_harmful": int((labels_l.label == "harmful").sum()),
        "n_useful": int((labels_l.label == "useful").sum()),
        "n_groups": int(pairs_l.model.nunique()),
        "n_groups_harmful": int(labels_l[labels_l.label == "harmful"].model.nunique()),
        "detect": nested(summary_l, "ci", "tasks", "detect"),
        "correct": nested(summary_l, "ci", "tasks", "correct"),
        "coverage": nested(summary_l, "ci", "tasks", "coverage"),
        "contrasts_correct": contrast_family(
            pp_l, ["informative", "delta_corr", "cost_weighted", "stratified", "cheapest"],
            (50, 100), "correct", "all"),
    }

    (RES / "facts.json").write_text(json.dumps(facts, indent=2, default=float))
    print(f"wrote {RES / 'facts.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
