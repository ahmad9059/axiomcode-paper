"""Task-selection policies.

Every policy answers one question: given ``k`` tasks' worth of budget, which
tasks should the auditor run?

Two correctness rules apply to all policies:

* **No test-pair leakage.**  Any statistic a policy uses (task difficulty,
  sensitivity to changes, correlation with benchmark score) is computed from
  the *development* folds only.  The policy sees the task universe, the task
  metadata, and development outcomes; it never sees the update it is judging.
* **Matched budget.**  Policies are compared at the same number of rollouts
  (``budget_unit="tasks"``) or the same dollar spend
  (``budget_unit="usd"``).  A policy cannot buy extra information.

The policy set deliberately includes cheap, dumb baselines.  If a
sophisticated selector cannot beat stratified random sampling, that is a
result worth reporting.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd


@dataclass
class TaskFeatures:
    """Development-fold statistics about each task."""

    instance_id: np.ndarray
    repo: np.ndarray          # integer codes
    repo_names: np.ndarray    # code -> repository name
    cost: np.ndarray          # median USD per run
    difficulty: np.ndarray    # mean resolve rate across dev systems
    sensitivity: np.ndarray   # mean |y_cand - y_base| across dev pairs
    corr: np.ndarray          # DeltaSelect-style point-biserial correlation

    def __len__(self) -> int:
        return len(self.instance_id)


def compute_features(
    outcomes: pd.DataFrame,
    pairs_dev: pd.DataFrame,
    tasks: pd.DataFrame,
    cost_column: str = "cost_median_usd",
) -> TaskFeatures:
    """Derive per-task statistics from development pairs only."""
    instance_index = outcomes.index
    task_meta = tasks.set_index("instance_id").reindex(instance_index)

    repos = task_meta["repo"].to_numpy()
    repo_names, repo_codes = np.unique(repos, return_inverse=True)

    cost = task_meta[cost_column].to_numpy(dtype=float)
    cost = np.where(np.isfinite(cost), cost, np.nanmedian(cost))

    y = outcomes.to_numpy(dtype=np.float32)  # instances x systems
    system_ids = list(outcomes.columns)
    position = {s: i for i, s in enumerate(system_ids)}

    used = [
        (position[r.base_id], position[r.cand_id])
        for r in pairs_dev.itertuples()
        if r.base_id in position and r.cand_id in position
    ]
    if used:
        base_idx = np.array([u[0] for u in used])
        cand_idx = np.array([u[1] for u in used])
        diffs = np.abs(y[:, cand_idx] - y[:, base_idx])  # instances x pairs
        sensitivity = diffs.mean(axis=1)
    else:
        sensitivity = np.zeros(len(instance_index), dtype=float)

    # Difficulty: mean resolve rate over development systems.
    dev_systems = sorted({s for pair in used for s in pair})
    if dev_systems:
        difficulty = y[:, dev_systems].mean(axis=1)
        rates = y[:, dev_systems].mean(axis=0)
        corr = _point_biserial(y[:, dev_systems], rates)
    else:
        difficulty = np.full(len(instance_index), 0.5)
        corr = np.zeros(len(instance_index))

    return TaskFeatures(
        instance_id=instance_index.to_numpy(),
        repo=repo_codes,
        repo_names=repo_names,
        cost=cost,
        difficulty=difficulty,
        sensitivity=sensitivity,
        corr=corr,
    )


def _point_biserial(x: np.ndarray, rates: np.ndarray) -> np.ndarray:
    """Correlation between each task's outcome vector and system skill.

    ``x`` is instances x systems (0/1), ``rates`` is the per-system resolve
    rate.  Tasks that every system resolves (or every system fails) carry no
    signal and get zero.
    """
    xc = x - x.mean(axis=1, keepdims=True)
    rc = rates - rates.mean()
    num = (xc * rc).sum(axis=1)
    den = np.sqrt((xc ** 2).sum(axis=1) * (rc ** 2).sum())
    out = np.zeros(x.shape[0])
    mask = den > 1e-12
    out[mask] = num[mask] / den[mask]
    return out


def _top_k(scores: np.ndarray, k: int, rng: np.random.Generator) -> np.ndarray:
    """Indices of the k highest scores, ties broken at random."""
    jitter = rng.random(len(scores))
    order = np.lexsort((jitter, -scores))
    return np.sort(order[:k])


def _weighted_without_replacement(
    weights: np.ndarray, k: int, rng: np.random.Generator
) -> np.ndarray:
    w = np.clip(weights, 0, None)
    if w.sum() <= 0:
        w = np.ones_like(w)
    p = w / w.sum()
    k = min(k, int((p > 0).sum()))
    chosen = rng.choice(len(w), size=k, replace=False, p=p)
    return np.sort(chosen)


def _stratified(
    features: TaskFeatures, k: int, rng: np.random.Generator, score: np.ndarray | None
) -> np.ndarray:
    """Proportional allocation across repositories, then sample within."""
    repos = features.repo
    names, counts = np.unique(repos, return_counts=True)
    total = counts.sum()
    alloc = np.maximum(1, np.floor(k * counts / total).astype(int))
    # Correct rounding so the total is exactly k.
    while alloc.sum() > k:
        alloc[np.argmax(alloc)] -= 1
    while alloc.sum() < k:
        alloc[np.argmin(alloc / counts)] += 1
    chosen: list[int] = []
    for repo, n_take in zip(names, alloc):
        idx = np.flatnonzero(repos == repo)
        n_take = int(min(n_take, len(idx)))
        if score is None:
            picked = rng.choice(idx, size=n_take, replace=False)
        else:
            picked = _top_k(score[idx], n_take, rng)
            picked = idx[picked]
        chosen.extend(picked.tolist())
    return np.sort(np.array(chosen, dtype=int))


# ---------------------------------------------------------------------------
# Policy definitions
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Policy:
    name: str
    description: str
    select: Callable[[TaskFeatures, int, np.random.Generator], np.ndarray]
    adaptive: bool = False


def _random(f: TaskFeatures, k: int, rng: np.random.Generator) -> np.ndarray:
    return np.sort(rng.choice(len(f), size=min(k, len(f)), replace=False))


def _cheapest(f: TaskFeatures, k: int, rng: np.random.Generator) -> np.ndarray:
    return _top_k(-f.cost, k, rng)


def _most_expensive(f: TaskFeatures, k: int, rng: np.random.Generator) -> np.ndarray:
    return _top_k(f.cost, k, rng)


def _hardest(f: TaskFeatures, k: int, rng: np.random.Generator) -> np.ndarray:
    return _top_k(-f.difficulty, k, rng)


def _informative(f: TaskFeatures, k: int, rng: np.random.Generator) -> np.ndarray:
    return _top_k(f.sensitivity, k, rng)


def _delta_corr(f: TaskFeatures, k: int, rng: np.random.Generator) -> np.ndarray:
    return _top_k(np.abs(f.corr), k, rng)


def _stratified_random(f: TaskFeatures, k: int, rng: np.random.Generator) -> np.ndarray:
    return _stratified(f, k, rng, score=None)


def _stratified_informative(f: TaskFeatures, k: int, rng: np.random.Generator) -> np.ndarray:
    return _stratified(f, k, rng, score=f.sensitivity)


def _neyman(f: TaskFeatures, k: int, rng: np.random.Generator) -> np.ndarray:
    """Cost-aware optimal allocation: weight by sensitivity / sqrt(cost)."""
    weights = (f.sensitivity + 1e-6) / np.sqrt(np.maximum(f.cost, 1e-9))
    return _weighted_without_replacement(weights, k, rng)


POLICIES: dict[str, Policy] = {
    p.name: p
    for p in [
        Policy("random", "Uniform random tasks", _random),
        Policy("stratified", "Random within proportional-per-repository strata", _stratified_random),
        Policy("cheapest", "Cheapest tasks first", _cheapest),
        Policy("priciest", "Most expensive tasks first", _most_expensive),
        Policy("hardest", "Lowest historical resolve rate first", _hardest),
        Policy("informative", "Highest historical sensitivity to updates", _informative),
        Policy("delta_corr", "DeltaSelect-style: highest task/score correlation", _delta_corr),
        Policy("strat_inf", "Repository strata, most sensitive within stratum", _stratified_informative),
        Policy("neyman", "Cost-aware optimal allocation", _neyman),
    ]
}


def order_by_policy(
    policy: Policy, features: TaskFeatures, rng: np.random.Generator
) -> np.ndarray:
    """Full ordering of tasks, used for sequential and dollar-budget sampling."""
    n = len(features)
    order = policy.select(features, n, rng)
    # ``select`` returns a set, not an order, for stratified policies; recover a
    # stable order by sorting the selected indices by the policy's intent when
    # possible, otherwise keep the returned order.
    return order


def priority_order(
    policy: Policy, features: TaskFeatures, rng: np.random.Generator
) -> np.ndarray:
    """A strict ordering of all tasks for a policy.

    Used when a budget is expressed in dollars, or when an adaptive policy
    needs to know which task to buy next.
    """
    key = {
        "random": rng.random(len(features)),
        "stratified": rng.random(len(features)),
        "cheapest": -features.cost,
        "priciest": features.cost,
        "hardest": -features.difficulty,
        "informative": features.sensitivity,
        "delta_corr": np.abs(features.corr),
        "strat_inf": features.sensitivity,
        "neyman": features.sensitivity / np.sqrt(np.maximum(features.cost, 1e-9)),
    }[policy.name]
    jitter = rng.random(len(features)) * 1e-9
    return np.argsort(-(key + jitter))
