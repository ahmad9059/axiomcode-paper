"""Matched-budget replay of the audit decision.

For every fold, task-level statistics are derived from development pairs only,
then every policy judges every held-out pair at every budget.  Because the pair
is judged by the same outcomes regardless of policy, differences in error rates
are attributable to *what the policy chose to measure*, not to which update it
happened to see.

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
    budgets: tuple[int, ...] = (10, 25, 50, 100, 200)
    usd_budgets: tuple[float, ...] = (25.0, 50.0, 100.0, 200.0)
    rules: tuple[str, ...] = ("point", "ci")
    reps: int = 20
    folds: int = 5
    seed: int = 20261210
    min_tasks: int = 5
    margin: float = 0.02


def _fold_assignment(pairs: pd.DataFrame, folds: int, seed: int) -> np.ndarray:
    """Stratify folds by the sign of the true effect so each fold sees both."""
    rng = np.random.default_rng(seed)
    fold = np.empty(len(pairs), dtype=int)
    strata = np.where(pairs.delta_true.to_numpy() < 0, "neg", "pos")
    for name in np.unique(strata):
        idx = np.flatnonzero(strata == name)
        rng.shuffle(idx)
        for pos, i in enumerate(idx):
            fold[i] = pos % folds
    return fold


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
    rng_master = np.random.default_rng(config.seed)
    fold = _fold_assignment(pairs, config.folds, config.seed)
    pairs = pairs.assign(fold=fold)

    diff_matrix = outcomes.to_numpy(dtype=np.float32)
    position = {s: i for i, s in enumerate(outcomes.columns)}

    records: list[dict] = []
    for f in range(config.folds):
        dev = pairs[pairs.fold != f]
        test = pairs[pairs.fold == f]
        features = compute_features(outcomes, dev, tasks)

        for pair in test.itertuples():
            base_col = diff_matrix[:, position[pair.base_id]]
            cand_col = diff_matrix[:, position[pair.cand_id]]
            diffs = cand_col - base_col
            costs = features.cost

            for policy_name in policies:
                # Held-out sampling variance is seeded per (fold, pair, policy)
                # so that every budget and rule sees the same draws.
                for rep in range(config.reps):
                    rng = np.random.default_rng(
                        _stable_seed(f, pair.pair_id, policy_name, rep)
                    )
                    for k in config.budgets:
                        idx = _selected(policy_name, features, k, rng)
                        est = estimate(diffs[idx], 2.0 * costs[idx])
                        for rule in config.rules:
                            records.append(
                                _record(pair, policy_name, "tasks", k, rule, rep, est,
                                        decide(est, config.margin, rule))
                            )
                    for budget in config.usd_budgets:
                        idx = _within_budget(policy_name, features, budget, rng, config.min_tasks)
                        est = estimate(diffs[idx], 2.0 * costs[idx])
                        for rule in config.rules:
                            records.append(
                                _record(pair, policy_name, "usd", budget, rule, rep, est,
                                        decide(est, config.margin, rule))
                            )
    return pd.DataFrame(records)


def _stable_seed(*parts) -> int:
    """Process-independent seed so runs are bit-for-bit reproducible."""
    return zlib.crc32(repr(parts).encode("utf8"))


def _record(pair, policy, unit, budget, rule, rep, est, decision) -> dict:
    return {
        "fold": int(pair.fold),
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
        "se": est.se,
        "cost_usd": est.cost_usd,
        "decision": decision.value,
    }


def sequential(
    outcomes: pd.DataFrame,
    pairs: pd.DataFrame,
    tasks: pd.DataFrame,
    policies: list[str],
    max_budget: int,
    batch: int = 5,
    margin: float = 0.02,
    rule: str = "ci",
    seed: int = 20261210,
    folds: int = 5,
) -> pd.DataFrame:
    """Adaptive audit: buy tasks in priority order until a decision is reached.

    Cost is whatever the policy spent to reach a decision, capped at
    ``max_budget`` tasks.  The gate is applied to a running interval, so an
    early stop is only possible when the evidence is already decisive.
    """
    fold = _fold_assignment(pairs, folds, seed)
    pairs = pairs.assign(fold=fold)
    matrix = outcomes.to_numpy(dtype=np.float32)
    position = {s: i for i, s in enumerate(outcomes.columns)}

    rows = []
    for f in range(folds):
        dev = pairs[pairs.fold != f]
        features = compute_features(outcomes, dev, tasks)
        for pair in pairs[pairs.fold == f].itertuples():
            diffs = matrix[:, position[pair.cand_id]] - matrix[:, position[pair.base_id]]
            for policy_name in policies:
                rng = np.random.default_rng(_stable_seed(f, pair.pair_id, policy_name, "seq"))
                order = priority_order(POLICIES[policy_name], features, rng)
                decided = False
                for k in range(batch, max_budget + 1, batch):
                    idx = order[:k]
                    est = estimate(diffs[idx], 2.0 * features.cost[idx])
                    decision = decide(est, margin, rule)
                    if decision is not Decision.INCONCLUSIVE:
                        rows.append(
                            {
                                "fold": f,
                                "pair_id": pair.pair_id,
                                "model": pair.model,
                                "delta_true": float(pair.delta_true),
                                "delta_lo": float(pair.delta_lo),
                                "delta_hi": float(pair.delta_hi),
                                "policy": policy_name,
                                "n_tasks": k,
                                "delta_hat": est.delta,
                                "se": est.se,
                                "cost_usd": est.cost_usd,
                                "decision": decision.value,
                                "stopped_early": True,
                            }
                        )
                        decided = True
                        break
                if not decided:
                    idx = order[:max_budget]
                    est = estimate(diffs[idx], 2.0 * features.cost[idx])
                    rows.append(
                        {
                            "fold": f,
                            "pair_id": pair.pair_id,
                            "model": pair.model,
                            "delta_true": float(pair.delta_true),
                            "delta_lo": float(pair.delta_lo),
                            "delta_hi": float(pair.delta_hi),
                            "policy": policy_name,
                            "n_tasks": max_budget,
                            "delta_hat": est.delta,
                            "se": est.se,
                            "cost_usd": est.cost_usd,
                            "decision": Decision.INCONCLUSIVE.value,
                            "stopped_early": False,
                        }
                    )
    return pd.DataFrame(rows)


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
    single flipped result moves the group mean by ten points, which would make
    the masking rate an artefact of small groups.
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
