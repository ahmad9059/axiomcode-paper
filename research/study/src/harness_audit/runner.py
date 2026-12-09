"""Matched-budget replay of the audit decision.

For every update the task-level statistics are computed from *other* updates
that share no system with it. This is stricter than splitting pairs into folds:
a held-out pair can share a system with a training pair, and the two paired
difference vectors then sum to the held-out one. Excluding both endpoints makes
that reconstruction impossible.

Cost convention: one task requires two rollouts (base and candidate), so a
selected task costs ``2 * task_cost``.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .corpus import repo_deltas
from .decision import Decision, decide, estimate
from .policies import POLICIES, TaskFeatures, compute_features, priority_order


@dataclass
class RunConfig:
    budgets: tuple[int, ...] = (5, 10, 25, 50, 100, 200, 300, 400)
    usd_budgets: tuple[float, ...] = (10.0, 25.0, 50.0, 100.0, 200.0, 400.0)
    rules: tuple[str, ...] = ("point", "ci")
    reps: int = 20
    folds: int = 5
    seed: int = 20261210
    min_tasks: int = 5
    margin: float = 0.02


def _stable_seed(*parts) -> int:
    """Process-independent seed so runs are bit-for-bit reproducible."""
    return zlib.crc32(repr(parts).encode("utf8"))


def development_pairs(pairs: pd.DataFrame, base_id: str, cand_id: str) -> pd.DataFrame:
    """Updates that share no system with the update being judged."""
    involved = {base_id, cand_id}
    mask = ~pairs.base_id.isin(involved) & ~pairs.cand_id.isin(involved)
    return pairs[mask]


def _selected(
    policy_name: str,
    features: TaskFeatures,
    k: int,
    rng: np.random.Generator,
) -> np.ndarray:
    return POLICIES[policy_name].select(features, k, rng)


def _within_budget(
    policy_name: str,
    features: TaskFeatures,
    budget_usd: float,
    rng: np.random.Generator,
    min_tasks: int,
) -> np.ndarray:
    order = priority_order(POLICIES[policy_name], features, rng)
    paid = 2.0 * features.cost[order]
    cumulative = np.cumsum(paid)
    take = int(np.searchsorted(cumulative, budget_usd, side="right"))
    take = max(take, min(min_tasks, len(order)))
    return np.sort(order[:take])


def run(
    outcomes: pd.DataFrame,
    pairs: pd.DataFrame,
    tasks: pd.DataFrame,
    config: RunConfig | None = None,
    policies: list[str] | None = None,
) -> pd.DataFrame:
    config = config or RunConfig()
    policies = policies or list(POLICIES)
    matrix = outcomes.to_numpy(dtype=np.float32)
    position = {s: i for i, s in enumerate(outcomes.columns)}
    population = len(outcomes)

    records: list[dict] = []
    for pair in pairs.itertuples():
        dev = development_pairs(pairs, pair.base_id, pair.cand_id)
        features = compute_features(outcomes, dev, tasks)
        diffs = matrix[:, position[pair.cand_id]] - matrix[:, position[pair.base_id]]
        costs = features.cost

        for policy_name in policies:
            for rep in range(config.reps):
                rng = np.random.default_rng(
                    _stable_seed(pair.pair_id, policy_name, rep)
                )
                for k in config.budgets:
                    idx = _selected(policy_name, features, k, rng)
                    est = estimate(diffs[idx], 2.0 * costs[idx], population_size=population)
                    for rule in config.rules:
                        records.append(
                            _record(pair, policy_name, "tasks", k, rule, rep, est,
                                    decide(est, config.margin, rule))
                        )
                for budget in config.usd_budgets:
                    idx = _within_budget(policy_name, features, budget, rng, config.min_tasks)
                    est = estimate(diffs[idx], 2.0 * costs[idx], population_size=population)
                    for rule in config.rules:
                        records.append(
                            _record(pair, policy_name, "usd", budget, rule, rep, est,
                                    decide(est, config.margin, rule))
                        )
    return pd.DataFrame(records)


def _record(pair, policy, unit, budget, rule, rep, est, decision) -> dict:
    return {
        "pair_id": pair.pair_id,
        "model": pair.model,
        "base_id": pair.base_id,
        "cand_id": pair.cand_id,
        "delta_true": float(pair.delta_true),
        "delta_lo": float(pair.delta_lo),
        "delta_hi": float(pair.delta_hi),
        "policy": policy,
        "budget_unit": unit,
        "budget": budget,
        "rule": rule,
        "rep": int(rep),
        "n_tasks": est.n,
        "delta_hat": est.delta,
        "est_lo": est.lo,
        "est_hi": est.hi,
        "se": est.se,
        "cost_usd": est.cost_usd,
        "decision": decision.value,
    }


def sequential(
    outcomes: pd.DataFrame,
    pairs: pd.DataFrame,
    tasks: pd.DataFrame,
    policies: list[str],
    max_budget: int = 400,
    batch: int = 5,
    margin: float = 0.02,
    rule: str = "ci",
    z: float = 1.96,
    seed: int = 20261210,
) -> pd.DataFrame:
    """Adaptive audit: buy tasks in priority order until a decision is reached.

    The stopping rule is evaluated as a decision heuristic, not as a
    group-sequential test with nominal coverage: the paper measures its error
    rates against the full-suite effect rather than assuming an anytime-valid
    guarantee.
    """
    matrix = outcomes.to_numpy(dtype=np.float32)
    position = {s: i for i, s in enumerate(outcomes.columns)}
    population = len(outcomes)

    rows = []
    for pair in pairs.itertuples():
        dev = development_pairs(pairs, pair.base_id, pair.cand_id)
        features = compute_features(outcomes, dev, tasks)
        diffs = matrix[:, position[pair.cand_id]] - matrix[:, position[pair.base_id]]
        for policy_name in policies:
            rng = np.random.default_rng(_stable_seed(pair.pair_id, policy_name, "seq"))
            order = priority_order(POLICIES[policy_name], features, rng)
            decided = False
            for k in range(batch, max_budget + 1, batch):
                idx = order[:k]
                est = estimate(diffs[idx], 2.0 * features.cost[idx],
                               z=z, population_size=population)
                decision = decide(est, margin, rule)
                if decision is not Decision.INCONCLUSIVE:
                    rows.append(_seq_row(pair, policy_name, k, est, decision, True))
                    decided = True
                    break
            if not decided:
                idx = order[:max_budget]
                est = estimate(diffs[idx], 2.0 * features.cost[idx],
                               z=z, population_size=population)
                rows.append(_seq_row(pair, policy_name, max_budget, est,
                                     Decision.INCONCLUSIVE, False))
    return pd.DataFrame(rows)


def _seq_row(pair, policy_name, k, est, decision, stopped) -> dict:
    return {
        "pair_id": pair.pair_id,
        "model": pair.model,
        "delta_true": float(pair.delta_true),
        "delta_lo": float(pair.delta_lo),
        "delta_hi": float(pair.delta_hi),
        "policy": policy_name,
        "n_tasks": k,
        "delta_hat": est.delta,
        "est_lo": est.lo,
        "est_hi": est.hi,
        "se": est.se,
        "cost_usd": est.cost_usd,
        "decision": decision.value,
        "stopped_early": bool(stopped),
    }


def group_harm(
    outcomes: pd.DataFrame,
    pairs: pd.DataFrame,
    tasks: pd.DataFrame,
    margin: float = 0.02,
    min_repo_tasks: int = 10,
) -> pd.DataFrame:
    """For each update, does an aggregate pass hide a repository-level regression?

    An update is *masked* when the full-suite delta is at or above zero but at
    least one repository regresses by more than ``margin``.  Repositories with
    fewer than ``min_repo_tasks`` tasks are ignored: on a handful of tasks a
    single flipped result moves the group mean by ten points.
    """
    rows = []
    for pair in pairs.itertuples():
        delta = repo_deltas(outcomes, pair, tasks)
        delta = delta[delta.n >= min_repo_tasks]
        aggregate = float(pair.delta_true)
        worst = float(delta.delta.min())
        worst_repo = str(delta.delta.idxmin())
        rows.append(
            {
                "pair_id": pair.pair_id,
                "model": pair.model,
                "aggregate": aggregate,
                "worst_repo": worst_repo,
                "worst_repo_delta": worst,
                "n_repos": int(len(delta)),
                "masked": bool(aggregate >= 0 and worst < -margin),
            }
        )
    return pd.DataFrame(rows)
