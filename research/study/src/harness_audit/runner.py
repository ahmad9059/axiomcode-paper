"""Matched-budget replay of the audit decision.

For each comparison, a policy produces one ordering of the task universe per
repetition. The same ordering drives all three protocols:

* fixed budgets take the first ``k`` tasks;
* dollar budgets take the longest prefix whose paired cost fits under the cap;
* sequential audits walk the ordering in batches and stop at the first decisive
  verdict.

Task statistics come from comparisons sharing no system with the one being
judged. A held-out pair ``(A, B)`` could otherwise be reconstructed from
training pairs ``(A, C)`` and ``(C, B)``, since ``d_AB = d_AC + d_CB``.

Cost convention: one task requires two rollouts (base and candidate), so a
selected task costs ``2 * task_cost`` under the common reference prices.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .corpus import repo_deltas
from .decision import as_fraction, decide_arrays, half_width, z_for
from .policies import POLICIES, compute_features


@dataclass
class RunConfig:
    budgets: tuple[int, ...] = (5, 10, 25, 50, 100, 200, 300, 400)
    usd_budgets: tuple[float, ...] = (10.0, 25.0, 50.0, 100.0, 200.0, 400.0)
    reps: int = 20
    seed: int = 20261210
    margin: float = 0.02
    alpha: float = 0.05
    seq_batch: int = 5
    seq_cap: int = 400
    policies: tuple[str, ...] = field(default_factory=lambda: tuple(POLICIES))


def _stable_seed(*parts) -> int:
    """Process-independent seed so runs are bit-for-bit reproducible."""
    return zlib.crc32(repr(parts).encode("utf8"))


def development_pairs(pairs: pd.DataFrame, base_id: str, cand_id: str) -> pd.DataFrame:
    """Comparisons that share no system with the comparison being judged."""
    involved = {base_id, cand_id}
    mask = ~pairs.base_id.isin(involved) & ~pairs.cand_id.isin(involved)
    return pairs[mask]


def outcome_codes(outcomes: pd.DataFrame, base_id: str, cand_id: str) -> np.ndarray:
    """Per-task code: 0 neither, 1 loss (base only), 2 gain (candidate only), 3 both."""
    yb = outcomes[base_id].to_numpy().astype(np.int8)
    yc = outcomes[cand_id].to_numpy().astype(np.int8)
    return (2 * yc + yb).astype(np.int8)


def sequential_schedules(config: RunConfig, population: int) -> tuple:
    """Look schedules as ``(name, looks, z)``.

    The cap is 80% of the suite (400 of 500 on Verified), so the audit never
    silently becomes a census. The planned schedule looks every five tasks with
    a nominal and a Bonferroni threshold; a post-hoc sensitivity schedule looks
    every 50 tasks with its own Bonferroni threshold.
    """
    cap = min(config.seq_cap, int(0.8 * population))
    looks = np.arange(config.seq_batch, cap + 1, config.seq_batch)
    looks_50 = np.arange(50, cap + 1, 50)
    return (
        ("nominal", looks, z_for(config.alpha, 1)),
        ("bonferroni", looks, z_for(config.alpha, len(looks))),
        ("bonferroni50", looks_50, z_for(config.alpha, len(looks_50))),
    )


def run(
    outcomes: pd.DataFrame,
    pairs: pd.DataFrame,
    tasks: pd.DataFrame,
    config: RunConfig | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (fixed-budget decisions, sequential decisions)."""
    config = config or RunConfig()
    population = len(outcomes)
    margin = as_fraction(config.margin)
    z_nominal = z_for(config.alpha, 1)
    schedules = sequential_schedules(config, population)
    budgets = np.asarray([b for b in config.budgets if b <= population], dtype=int)
    usd = np.asarray(config.usd_budgets, dtype=float)

    fixed_cols: dict[str, list] = {key: [] for key in (
        "pair_id", "policy", "rep", "rule", "budget_unit", "budget", "n_tasks",
        "gain", "loss", "half_width", "cost_usd", "covers", "decision")}
    seq_cols: dict[str, list] = {key: [] for key in (
        "pair_id", "policy", "rep", "threshold", "n_tasks", "gain", "loss",
        "cost_usd", "decision", "stopped_early")}
    width = len(budgets) + len(usd)
    units = np.array(["tasks"] * len(budgets) + ["usd"] * len(usd))
    labels = np.concatenate([budgets.astype(float), usd])

    for pair in pairs.itertuples():
        dev = development_pairs(pairs, pair.base_id, pair.cand_id)
        features = compute_features(outcomes, dev, tasks)
        codes = outcome_codes(outcomes, pair.base_id, pair.cand_id)
        is_gain = (codes == 2).astype(np.int64)
        is_loss = (codes == 1).astype(np.int64)
        paired_cost = 2.0 * features.cost
        true_net = int(pair.net)

        for policy_name in config.policies:
            policy = POLICIES[policy_name]
            for rep in range(config.reps):
                rng = np.random.default_rng(_stable_seed(pair.pair_id, policy_name, rep))
                order = policy.order(features, rng)
                cum_gain = np.concatenate([[0], np.cumsum(is_gain[order])])
                cum_loss = np.concatenate([[0], np.cumsum(is_loss[order])])
                cum_cost = np.concatenate([[0.0], np.cumsum(paired_cost[order])])

                # Fixed task budgets and fixed dollar budgets share the same
                # prefix arithmetic: a sample is the first ``m`` tasks.
                usd_m = np.searchsorted(cum_cost[1:], usd + 1e-12, side="right")
                m = np.concatenate([budgets, usd_m])
                gain, loss = cum_gain[m], cum_loss[m]
                net = gain - loss
                hw = half_width(gain, loss, m, population, z_nominal)
                # covers: |net/m - true_net/N| <= hw, exact when hw == 0
                with np.errstate(divide="ignore", invalid="ignore"):
                    err = np.where(m > 0, net / np.maximum(m, 1) - true_net / population, np.nan)
                covers = np.where(hw == 0, net * population == true_net * m, np.abs(err) <= hw)
                for rule in ("point", "ci"):
                    decision = decide_arrays(net, m, hw, margin, rule)
                    fixed_cols["pair_id"].append(np.full(width, pair.pair_id, dtype=object))
                    fixed_cols["policy"].append(np.full(width, policy_name, dtype=object))
                    fixed_cols["rep"].append(np.full(width, rep))
                    fixed_cols["rule"].append(np.full(width, rule, dtype=object))
                    fixed_cols["budget_unit"].append(units)
                    fixed_cols["budget"].append(labels)
                    fixed_cols["n_tasks"].append(m)
                    fixed_cols["gain"].append(gain)
                    fixed_cols["loss"].append(loss)
                    fixed_cols["half_width"].append(hw)
                    fixed_cols["cost_usd"].append(cum_cost[m])
                    fixed_cols["covers"].append(covers)
                    fixed_cols["decision"].append(decision)

                # Sequential audits on the same ordering.
                for name, schedule, z in schedules:
                    g_l, l_l = cum_gain[schedule], cum_loss[schedule]
                    net_l = g_l - l_l
                    hw_l = half_width(g_l, l_l, schedule, population, z)
                    dec = decide_arrays(net_l, schedule, hw_l, margin, "ci")
                    decisive = np.flatnonzero(dec != "inconclusive")
                    stop = int(decisive[0]) if len(decisive) else len(schedule) - 1
                    k = int(schedule[stop])
                    seq_cols["pair_id"].append(pair.pair_id)
                    seq_cols["policy"].append(policy_name)
                    seq_cols["rep"].append(rep)
                    seq_cols["threshold"].append(name)
                    seq_cols["n_tasks"].append(k)
                    seq_cols["gain"].append(int(g_l[stop]))
                    seq_cols["loss"].append(int(l_l[stop]))
                    seq_cols["cost_usd"].append(float(cum_cost[k]))
                    seq_cols["decision"].append(dec[stop] if len(decisive) else "inconclusive")
                    seq_cols["stopped_early"].append(bool(len(decisive)))

    fixed = pd.DataFrame({key: np.concatenate(value) for key, value in fixed_cols.items()})
    seq = pd.DataFrame(seq_cols)
    meta = pairs[["pair_id", "model", "net", "n_tasks", "delta_true"]].rename(
        columns={"n_tasks": "suite_size"}
    )
    fixed = fixed.merge(meta, on="pair_id", how="left")
    seq = seq.merge(meta, on="pair_id", how="left")
    for frame in (fixed, seq):
        for column in ("pair_id", "policy", "decision", "model"):
            frame[column] = frame[column].astype("category")
    fixed["rule"] = fixed["rule"].astype("category")
    fixed["budget_unit"] = fixed["budget_unit"].astype("category")
    seq["threshold"] = seq["threshold"].astype("category")
    return fixed, seq


def group_harm(
    outcomes: pd.DataFrame,
    pairs: pd.DataFrame,
    tasks: pd.DataFrame,
    margin: float = 0.02,
    min_repo_tasks: int = 10,
) -> pd.DataFrame:
    """For each comparison, does a non-negative average hide a repository-level
    regression larger than the margin? Repositories with fewer than
    ``min_repo_tasks`` tasks are ignored."""
    rows = []
    for pair in pairs.itertuples():
        delta = repo_deltas(outcomes, pair, tasks)
        delta = delta[delta.n >= min_repo_tasks]
        aggregate = float(pair.delta_true)
        worst = float(delta.delta.min())
        rows.append(
            {
                "pair_id": pair.pair_id,
                "model": pair.model,
                "aggregate": aggregate,
                "worst_repo": str(delta.delta.idxmin()),
                "worst_repo_delta": worst,
                "n_repos": int(len(delta)),
                "masked": bool(pair.net >= 0 and worst < -margin),
            }
        )
    return pd.DataFrame(rows)
