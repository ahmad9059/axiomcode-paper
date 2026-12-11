"""Task-selection policies.

Every policy is defined as an *ordering* of the task universe. A fixed budget of
``k`` tasks buys the first ``k`` tasks of the ordering; a dollar budget buys the
longest prefix whose cost fits under the cap; a sequential audit walks the same
ordering until the gate decides. Defining policies this way guarantees that the
three protocols evaluate the same algorithm, which is what makes comparisons
across budget units meaningful.

Two correctness rules apply to all policies:

* **No test-pair leakage.** Task statistics (difficulty, sensitivity,
  task/score correlation) are computed from comparisons that share no system
  with the comparison being judged.
* **Matched budget.** Policies are compared at the same number of paired
  rollouts or the same spend; a dollar budget is never exceeded.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd


@dataclass
class TaskFeatures:
    """Development statistics about each task."""

    instance_id: np.ndarray
    repo: np.ndarray          # integer codes
    repo_names: np.ndarray    # code -> repository name
    cost: np.ndarray          # median USD per run
    difficulty: np.ndarray    # mean resolve rate across development systems
    sensitivity: np.ndarray   # mean |y_cand - y_base| across development pairs
    corr: np.ndarray          # point-biserial task/score correlation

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

    y = outcomes.to_numpy(dtype=np.float32)
    position = {s: i for i, s in enumerate(outcomes.columns)}
    used = [
        (position[r.base_id], position[r.cand_id])
        for r in pairs_dev.itertuples()
        if r.base_id in position and r.cand_id in position
    ]
    if used:
        base_idx = np.array([u[0] for u in used])
        cand_idx = np.array([u[1] for u in used])
        sensitivity = np.abs(y[:, cand_idx] - y[:, base_idx]).mean(axis=1)
        dev_systems = sorted({s for pair in used for s in pair})
        difficulty = y[:, dev_systems].mean(axis=1)
        rates = y[:, dev_systems].mean(axis=0)
        corr = _point_biserial(y[:, dev_systems], rates)
    else:
        sensitivity = np.zeros(len(instance_index))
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
    """Correlation between each task's outcome vector and system skill."""
    xc = x - x.mean(axis=1, keepdims=True)
    rc = rates - rates.mean()
    num = (xc * rc).sum(axis=1)
    den = np.sqrt((xc ** 2).sum(axis=1) * (rc ** 2).sum())
    out = np.zeros(x.shape[0])
    mask = den > 1e-12
    out[mask] = num[mask] / den[mask]
    return out


# ---------------------------------------------------------------------------
# Orderings
# ---------------------------------------------------------------------------


def _descending(score: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Indices sorted by score, highest first, ties broken at random."""
    jitter = rng.random(len(score))
    return np.lexsort((jitter, -score))


def _stratified_order(
    strata: np.ndarray, within: np.ndarray, rng: np.random.Generator
) -> np.ndarray:
    """Interleave strata so that every prefix is close to proportional.

    ``within`` is an ordering of all tasks; tasks keep that relative order inside
    their stratum. The r-th task of a stratum with ``m`` tasks gets the key
    ``(r + u) / m`` with one uniform offset ``u`` per stratum, and tasks are
    sorted by key. A prefix of length ``k`` then contains about ``k * m / N``
    tasks from each stratum.
    """
    keys = np.empty(len(strata), dtype=float)
    rank_in_order = np.empty(len(strata), dtype=int)
    rank_in_order[within] = np.arange(len(strata))
    for s in np.unique(strata):
        members = np.flatnonzero(strata == s)
        members = members[np.argsort(rank_in_order[members])]
        offset = rng.random()
        keys[members] = (np.arange(len(members)) + offset) / len(members)
    tie = rng.random(len(strata)) * 1e-12
    return np.argsort(keys + tie, kind="stable")


def _order_random(f: TaskFeatures, rng: np.random.Generator) -> np.ndarray:
    return rng.permutation(len(f))


def _order_stratified(f: TaskFeatures, rng: np.random.Generator) -> np.ndarray:
    return _stratified_order(f.repo, rng.permutation(len(f)), rng)


def _order_cheapest(f: TaskFeatures, rng: np.random.Generator) -> np.ndarray:
    return _descending(-f.cost, rng)


def _order_priciest(f: TaskFeatures, rng: np.random.Generator) -> np.ndarray:
    return _descending(f.cost, rng)


def _order_hardest(f: TaskFeatures, rng: np.random.Generator) -> np.ndarray:
    return _descending(-f.difficulty, rng)


def _order_sensitivity(f: TaskFeatures, rng: np.random.Generator) -> np.ndarray:
    return _descending(f.sensitivity, rng)


def _order_delta_corr(f: TaskFeatures, rng: np.random.Generator) -> np.ndarray:
    return _descending(np.abs(f.corr), rng)


def _order_strat_sensitive(f: TaskFeatures, rng: np.random.Generator) -> np.ndarray:
    return _stratified_order(f.repo, _descending(f.sensitivity, rng), rng)


def cost_weights(f: TaskFeatures, floor: float = 0.02) -> np.ndarray:
    """Sampling weight: sensitivity per square-root dollar, floored above zero.

    The floor keeps every task reachable. This is a heuristic inspired by
    optimal allocation, not classical Neyman allocation.
    """
    return (f.sensitivity + floor) / np.sqrt(np.maximum(f.cost, 1e-9))


def _order_cost_weighted(f: TaskFeatures, rng: np.random.Generator) -> np.ndarray:
    """Weighted random ordering (order sampling with keys ``U / w``).

    Taking the first ``k`` tasks is sequential Poisson sampling with
    inclusion probabilities approximately proportional to the weights.
    """
    w = cost_weights(f)
    keys = rng.random(len(f)) / w
    return np.argsort(keys, kind="stable")


@dataclass(frozen=True)
class Policy:
    name: str
    label: str
    description: str
    order: Callable[[TaskFeatures, np.random.Generator], np.ndarray]


POLICIES: dict[str, Policy] = {
    p.name: p
    for p in [
        Policy("random", "Random", "Uniform random ordering", _order_random),
        Policy("stratified", "Stratified random",
               "Random within repositories, interleaved proportionally", _order_stratified),
        Policy("cheapest", "Cheapest first", "Lowest cost first", _order_cheapest),
        Policy("priciest", "Priciest first", "Highest cost first", _order_priciest),
        Policy("hardest", "Hardest first", "Lowest development resolve rate first", _order_hardest),
        Policy("informative", "Sensitivity-ranked",
               "Highest development sensitivity first", _order_sensitivity),
        Policy("delta_corr", "DeltaSelect-style",
               "Highest |task/score correlation| first", _order_delta_corr),
        Policy("strat_inf", "Stratified + sensitive",
               "Sensitivity order inside repositories, interleaved", _order_strat_sensitive),
        Policy("cost_weighted", "Cost-weighted",
               "Random ordering weighted by sensitivity / sqrt(cost)", _order_cost_weighted),
    ]
}


def select(policy: Policy, features: TaskFeatures, k: int, rng: np.random.Generator) -> np.ndarray:
    """The first ``k`` tasks of the policy's ordering."""
    return np.sort(policy.order(features, rng)[:k])


def affordable_prefix(order: np.ndarray, cost: np.ndarray, budget_usd: float) -> int:
    """Length of the longest prefix whose paired cost fits under the cap."""
    cumulative = np.cumsum(2.0 * cost[order])
    return int(np.searchsorted(cumulative, budget_usd + 1e-12, side="right"))
