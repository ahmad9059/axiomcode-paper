"""Aggregation and uncertainty for the audit simulation.

The unit of analysis is the update. A stochastic policy is repeated, and the
quantity of interest is the probability that a *single* audit with a given
budget reaches the right verdict, estimated as the mean over repetitions. We do
not take a majority vote across repetitions: that would describe a twenty-audit
ensemble, which costs twenty times as much and is not the procedure a team
runs.

Intervals bootstrap over updates, because updates are the independent-ish case.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

DECISION_LABELS = ("accept", "reject", "inconclusive")


def label_updates(pairs: pd.DataFrame, margin: float = 0.02) -> pd.DataFrame:
    """Classify updates by their audited full-suite effect.

    Harmful means the recorded effect is at most minus the margin. We do not add
    a second significance filter: requiring an interval to exclude zero removes
    small regressions, which are exactly the cases an audit is most likely to
    miss. The ``label_strict`` column keeps that stricter population for a
    sensitivity check.
    """
    out = pairs.copy()
    out["label"] = np.where(
        out.delta_true <= -margin, "harmful",
        np.where(out.delta_true >= margin, "useful", "neutral"),
    )
    out["label_strict"] = np.where(
        (out.delta_hi < 0) & (out.delta_true <= -margin), "harmful",
        np.where((out.delta_lo > 0) & (out.delta_true >= margin), "useful", "neutral"),
    )
    return out


def attach_labels(runs: pd.DataFrame, pairs: pd.DataFrame, margin: float) -> pd.DataFrame:
    labels = label_updates(pairs, margin)[["pair_id", "label", "label_strict"]]
    return runs.merge(labels, on="pair_id", how="left")


def summarize(
    runs: pd.DataFrame,
    pairs: pd.DataFrame,
    margin: float = 0.02,
    n_boot: int = 2000,
    seed: int = 7,
) -> pd.DataFrame:
    """Per (unit, budget, policy, rule): verdict probabilities by truth class."""
    frame = attach_labels(runs, pairs, margin)
    keys = ["budget_unit", "budget", "policy", "rule", "pair_id"]
    for name in DECISION_LABELS:
        frame[name] = (frame.decision == name).astype(float)

    per_pair = frame.groupby(keys, as_index=False).agg(
        detect=("reject", "mean"),
        accept=("accept", "mean"),
        inconclusive=("inconclusive", "mean"),
        cost=("cost_usd", "mean"),
        n_tasks=("n_tasks", "mean"),
        label=("label", "first"),
        label_strict=("label_strict", "first"),
        delta_true=("delta_true", "first"),
        model=("model", "first"),
    )

    rng = np.random.default_rng(seed)
    rows = []
    for key, group in per_pair.groupby(["budget_unit", "budget", "policy", "rule"]):
        unit, budget, policy, rule = key
        harmful = group[group.label == "harmful"]
        useful = group[group.label == "useful"]
        neutral = group[group.label == "neutral"]
        row = {
            "budget_unit": unit,
            "budget": budget,
            "policy": policy,
            "rule": rule,
            "n_harmful": int(len(harmful)),
            "n_useful": int(len(useful)),
            "n_neutral": int(len(neutral)),
            "n_tasks": float(group.n_tasks.mean()),
            "cost_usd": float(group.cost.mean()),
            "detect": float(harmful.detect.mean()) if len(harmful) else np.nan,
            "false_accept": float(harmful.accept.mean()) if len(harmful) else np.nan,
            "harm_inconclusive": float(harmful.inconclusive.mean()) if len(harmful) else np.nan,
            "false_reject": float(useful.detect.mean()) if len(useful) else np.nan,
            "accept_useful": float(useful.accept.mean()) if len(useful) else np.nan,
            "inconclusive_useful": float(useful.inconclusive.mean()) if len(useful) else np.nan,
            "false_alarm_neutral": float(neutral.detect.mean()) if len(neutral) else np.nan,
            "decisive": float((group.detect + group.accept).mean()),
        }
        row["detect_lo"], row["detect_hi"] = _boot_mean(
            harmful.detect.to_numpy(), rng, n_boot
        )
        row["false_reject_lo"], row["false_reject_hi"] = _boot_mean(
            useful.detect.to_numpy(), rng, n_boot
        )
        rows.append(row)
    return pd.DataFrame(rows)


def _boot_mean(values: np.ndarray, rng: np.random.Generator, n_boot: int) -> tuple[float, float]:
    if len(values) == 0:
        return (float("nan"), float("nan"))
    idx = rng.integers(0, len(values), size=(n_boot, len(values)))
    draws = values[idx].mean(axis=1)
    return (float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5)))


def decision_table(
    summary: pd.DataFrame, unit: str = "tasks", rule: str = "ci", metric: str = "detect"
) -> pd.DataFrame:
    subset = summary[(summary.budget_unit == unit) & (summary.rule == rule)]
    return subset.pivot(index="policy", columns="budget", values=metric)


def paired_test(
    runs: pd.DataFrame,
    pairs: pd.DataFrame,
    margin: float,
    policy_a: str,
    policy_b: str,
    unit: str,
    budget: float,
    rule: str,
) -> dict:
    """Paired comparison on the same updates.

    For each harmful update we compute the detection probability under each
    policy over repetitions, then test the paired differences with a Wilcoxon
    signed-rank test. The reported counts are pairs where A detects and B does
    not, and vice versa, using the per-pair probabilities (A > B, B > A).
    """
    frame = attach_labels(runs, pairs, margin)
    subset = frame[
        (frame.budget_unit == unit)
        & (frame.budget == budget)
        & (frame.rule == rule)
        & (frame.policy.isin([policy_a, policy_b]))
        & (frame.label == "harmful")
    ]
    table = (
        subset.groupby(["pair_id", "policy"]).decision.apply(
            lambda s: float((s == "reject").mean())
        ).unstack()
    ).dropna()
    if policy_a not in table or policy_b not in table:
        return {"a": policy_a, "b": policy_b, "a_only": 0, "b_only": 0, "p": 1.0,
                "mean_a": 0.0, "mean_b": 0.0, "n": 0}
    a = table[policy_a].to_numpy()
    b = table[policy_b].to_numpy()
    diff = a - b
    if np.allclose(diff, 0):
        p = 1.0
    else:
        p = float(stats.wilcoxon(a, b, zero_method="wilcox", alternative="two-sided").pvalue)
    return {
        "a": policy_a,
        "b": policy_b,
        "a_only": int((diff > 1e-9).sum()),
        "b_only": int((diff < -1e-9).sum()),
        "p": p,
        "mean_a": float(a.mean()),
        "mean_b": float(b.mean()),
        "n": int(len(diff)),
    }


def detection_threshold(
    summary: pd.DataFrame, rule: str = "ci", unit: str = "tasks", target: float = 0.9
) -> pd.DataFrame:
    subset = summary[(summary.rule == rule) & (summary.budget_unit == unit)]
    rows = []
    for policy, group in subset.groupby("policy"):
        group = group.sort_values("budget")
        hit = group[group.detect >= target]
        rows.append(
            {
                "policy": policy,
                "min_budget": int(hit.budget.min()) if len(hit) else None,
                "detect_at_max": float(group.detect.iloc[-1]),
                "cost_at_max": float(group.cost_usd.iloc[-1]),
            }
        )
    return pd.DataFrame(rows).sort_values("min_budget", na_position="last")


def power_curve(
    pairs: pd.DataFrame,
    declines: list[float],
    margin: float = 0.02,
    population_size: int = 500,
    target_power: float = 0.8,
) -> pd.DataFrame:
    """Tasks needed to establish that a true decline exceeds the margin.

    The gate rejects only when the upper bound is below ``-margin``, so the
    relevant separation is the distance between the true decline and the
    margin, not the distance from zero. A decline exactly at the margin has
    zero separation and cannot be resolved by any sample.
    """
    from .decision import required_n

    rows = []
    for decline in declines:
        distance = decline - margin
        if distance <= 1e-9:
            rows.append({
                "decline": decline, "distance": 0.0,
                "median_tasks": float(population_size),
                "p90_tasks": float(population_size),
                "share_detectable": 0.0,
            })
            continue
        needs = []
        for pair in pairs.itertuples():
            n = pair.n_tasks
            delta = pair.delta_true
            flip = (pair.n_gain + pair.n_loss) / n
            var = max(flip - delta ** 2, 1e-6)
            needs.append(
                required_n(np.sqrt(var), distance, population_size, power=target_power)
            )
        needs = np.asarray(needs)
        rows.append({
            "decline": decline,
            "distance": distance,
            "median_tasks": float(np.median(needs)),
            "p90_tasks": float(np.percentile(needs, 90)),
            "share_detectable": float(np.mean(needs < population_size)),
        })
    return pd.DataFrame(rows)
