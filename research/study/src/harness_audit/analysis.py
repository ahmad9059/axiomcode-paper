"""Aggregation and uncertainty for the audit simulation.

The unit of analysis is the *update*, not the rollout.  A policy that judges the
same harmful updates with twenty random draws each still has as many
independent cases as there are updates; averaging over draws only removes
sampling noise inside a case.  All intervals are therefore bootstrapped over
pairs.

Everything here is vectorised: the decision grid has hundreds of thousands of
rows and per-group Python loops make the analysis unusable.
"""

from __future__ import annotations

from math import comb

import numpy as np
import pandas as pd

DECISION_CODE = {"reject": -1.0, "inconclusive": 0.0, "accept": 1.0}


def label_updates(pairs: pd.DataFrame, margin: float = 0.02) -> pd.DataFrame:
    """Classify a real update by its audited full-suite effect.

    ``harmful`` requires both a point effect of at least ``margin`` and a
    bootstrap interval that excludes zero, so a noisy small difference is not
    promoted to a ground-truth label.
    """
    out = pairs.copy()
    out["label"] = np.where(
        out.delta_hi <= -margin, "harmful",
        np.where(out.delta_lo >= margin, "useful", "neutral"),
    )
    return out


def attach_labels(runs: pd.DataFrame, pairs: pd.DataFrame, margin: float) -> pd.DataFrame:
    labels = label_updates(pairs, margin)[["pair_id", "label"]]
    return runs.merge(labels, on="pair_id", how="left")


def _majority(frame: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """Most frequent decision per group across repetitions.

    Ties resolve to ``inconclusive``: if repeated draws disagree about whether
    an update is safe, the audit has not established anything, and calling that
    an acceptance would overstate the evidence.
    """
    order = ["inconclusive", "accept", "reject"]
    counts = (
        frame[keys + ["decision"]]
        .groupby(keys + ["decision"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=order, fill_value=0)
    )
    top = counts.max(axis=1)
    tied = counts.eq(top, axis=0).sum(axis=1) > 1
    result = counts.idxmax(axis=1).rename("decision")
    result = result.mask(tied, "inconclusive")
    return result.reset_index()


def summarize(
    runs: pd.DataFrame,
    pairs: pd.DataFrame,
    margin: float = 0.02,
    n_boot: int = 2000,
    seed: int = 7,
) -> pd.DataFrame:
    """Per (unit, budget, policy, rule): false-accept, false-reject, inconclusive."""
    frame = attach_labels(runs, pairs, margin)
    keys = ["budget_unit", "budget", "policy", "rule", "pair_id"]
    per_pair = _majority(frame, keys)
    per_pair = per_pair.merge(
        frame.groupby(keys, as_index=False).agg(
            cost=("cost_usd", "mean"),
            n_tasks=("n_tasks", "mean"),
            delta_true=("delta_true", "first"),
            label=("label", "first"),
        ),
        on=keys,
        how="left",
    )

    rng = np.random.default_rng(seed)
    rows = []
    group_keys = ["budget_unit", "budget", "policy", "rule"]
    for key, group in per_pair.groupby(group_keys, sort=True):
        unit, budget, policy, rule = key
        label = group.label.to_numpy()
        decision = group.decision.to_numpy()
        harmful = decision[label == "harmful"]
        useful = decision[label == "useful"]
        neutral = decision[label == "neutral"]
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
            "detect": _rate(harmful == "reject"),
            "false_accept": _rate(harmful == "accept"),
            "harm_inconclusive": _rate(harmful == "inconclusive"),
            "false_reject": _rate(useful == "reject"),
            "accept_useful": _rate(useful == "accept"),
            "inconclusive_useful": _rate(useful == "inconclusive"),
            "false_alarm_neutral": _rate(neutral == "reject"),
            "decisive": _rate(decision != "inconclusive"),
        }
        lo_d, hi_d = _boot_rate(
            harmful == "reject", rng, n_boot
        )
        lo_f, hi_f = _boot_rate(useful == "reject", rng, n_boot)
        row["detect_lo"], row["detect_hi"] = lo_d, hi_d
        row["false_reject_lo"], row["false_reject_hi"] = lo_f, hi_f
        rows.append(row)
    return pd.DataFrame(rows)


def _rate(mask: np.ndarray) -> float:
    return float(np.mean(mask)) if len(mask) else float("nan")


def _boot_rate(mask: np.ndarray, rng: np.random.Generator, n_boot: int) -> tuple[float, float]:
    n = len(mask)
    if n == 0:
        return (float("nan"), float("nan"))
    idx = rng.integers(0, n, size=(n_boot, n))
    values = mask.astype(float)[idx].mean(axis=1)
    return (float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5)))


def decision_table(
    summary: pd.DataFrame, unit: str = "tasks", rule: str = "ci", metric: str = "detect"
) -> pd.DataFrame:
    """Policy x budget matrix of one metric, for the paper tables."""
    subset = summary[(summary.budget_unit == unit) & (summary.rule == rule)]
    return subset.pivot(index="policy", columns="budget", values=metric)


def mcnemar(
    runs: pd.DataFrame,
    pairs: pd.DataFrame,
    margin: float,
    policy_a: str,
    policy_b: str,
    unit: str,
    budget: float,
    rule: str,
) -> dict:
    """Paired comparison of two policies on the same updates."""
    frame = attach_labels(runs, pairs, margin)
    subset = frame[
        (frame.budget_unit == unit)
        & (frame.budget == budget)
        & (frame.rule == rule)
        & (frame.policy.isin([policy_a, policy_b]))
    ]
    keys = ["pair_id", "policy"]
    table = _majority(subset, keys + ["rep"]).groupby(keys).decision.agg(
        lambda s: s.value_counts().idxmax()
    ).unstack()
    table = table.dropna()
    if policy_a not in table or policy_b not in table:
        return {"a": policy_a, "b": policy_b, "a_only": 0, "b_only": 0, "p": 1.0}
    a = table[policy_a] == "reject"
    b = table[policy_b] == "reject"
    n01 = int((a & ~b).sum())
    n10 = int((~a & b).sum())
    n = n01 + n10
    if n == 0:
        p = 1.0
    else:
        k = min(n01, n10)
        p = min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)
    return {"a": policy_a, "b": policy_b, "a_only": n01, "b_only": n10, "p": p}


def detection_threshold(
    summary: pd.DataFrame, rule: str = "ci", unit: str = "tasks", target: float = 0.9
) -> pd.DataFrame:
    """Smallest budget at which each policy reaches a detection target."""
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
    pairs: pd.DataFrame, margins: list[float], target_power: float = 0.8
) -> pd.DataFrame:
    """Tasks required to detect a given true effect, from observed flip rates.

    For each real update we know the per-task paired-difference variance from
    its observed gain and loss counts.  The required sample size for a
    two-sided test at five percent with the given power follows from that
    variance, so
    the curve is derived from the corpus rather than assumed.
    """
    from .decision import required_n

    rows = []
    for margin in margins:
        needs = []
        for pair in pairs.itertuples():
            n = pair.n_tasks
            delta = pair.delta_true
            flip = (pair.n_gain + pair.n_loss) / n
            var = max(flip - delta ** 2, 1e-6)
            needs.append(required_n(np.sqrt(var), margin, power=target_power))
        needs = np.asarray(needs)
        rows.append(
            {
                "margin": margin,
                "median_tasks": float(np.median(needs)),
                "p90_tasks": float(np.percentile(needs, 90)),
                "share_detectable": float(np.mean(needs <= 500)),
            }
        )
    return pd.DataFrame(rows)
