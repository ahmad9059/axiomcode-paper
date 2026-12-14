"""Aggregation and uncertainty for the audit replay.

The unit of analysis is the comparison. Each stochastic policy is repeated, and
the quantity of interest is the probability that a *single* audit reaches a
verdict, estimated as the mean over repetitions.

Comparisons share systems and cluster into model groups, so policy contrasts are
tested at the group level: an exact sign-flip test on group means, in which each
model group counts once, with Holm adjustment over a declared family of
contrasts. Leave-one-group-out ranges show whether one group drives a contrast.
"""

from __future__ import annotations

from fractions import Fraction
from itertools import product

import numpy as np
import pandas as pd

from .decision import as_fraction, required_n, z_for

BANDS = ("inside", "just", "clearly", "large")
BAND_LABELS = {
    "inside": r"$<2$\,pp",
    "just": r"2--5\,pp",
    "clearly": r"5--10\,pp",
    "large": r"$\ge 10$\,pp",
}


def label_frame(pairs: pd.DataFrame, margin: float = 0.02) -> pd.DataFrame:
    """Exact labels and decline bands from integer counts.

    harmful: Delta <= -margin; useful: Delta >= +margin; neutral otherwise.
    Bands describe declines: inside (0 < decline < margin), just
    (margin <= decline < 5 pp), clearly (5 to 10 pp), large (>= 10 pp).
    """
    m = as_fraction(margin)
    rows = []
    for r in pairs.itertuples():
        delta = Fraction(int(r.net), int(r.n_tasks))
        label = "harmful" if delta <= -m else ("useful" if delta >= m else "neutral")
        decline = -delta
        if decline <= 0:
            band = "none"
        elif decline < m:
            band = "inside"
        elif decline < Fraction(5, 100):
            band = "just"
        elif decline < Fraction(10, 100):
            band = "clearly"
        else:
            band = "large"
        strict = "harmful" if (label == "harmful" and r.delta_hi < 0) else (
            "useful" if (label == "useful" and r.delta_lo > 0) else "neutral")
        rows.append({
            "pair_id": r.pair_id,
            "model": r.model,
            "label": label,
            "label_strict": strict,
            "band": band,
            "delta_true": float(delta),
        })
    return pd.DataFrame(rows)


def per_pair(runs: pd.DataFrame, labels: pd.DataFrame) -> pd.DataFrame:
    """Verdict probabilities per (unit, budget, policy, rule, comparison)."""
    work = runs[["budget_unit", "budget", "policy", "rule", "pair_id", "decision",
                 "cost_usd", "n_tasks", "covers", "gain", "loss"]].copy()
    work["reject"] = (work.decision == "reject").astype(float)
    work["accept"] = (work.decision == "accept").astype(float)
    work["hold"] = (work.decision == "inconclusive").astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        work["delta_hat"] = (work.gain - work.loss) / work.n_tasks.where(work.n_tasks > 0)
    keys = ["budget_unit", "budget", "policy", "rule", "pair_id"]
    out = work.groupby(keys, observed=True, as_index=False).agg(
        reject=("reject", "mean"),
        accept=("accept", "mean"),
        hold=("hold", "mean"),
        cost=("cost_usd", "mean"),
        n_tasks=("n_tasks", "mean"),
        covers=("covers", "mean"),
        delta_hat=("delta_hat", "mean"),
    )
    out = out.merge(labels, on="pair_id", how="left")
    out["correct"] = np.where(out.label == "harmful", out.reject, out.accept)
    return out


def summarize(pp: pd.DataFrame) -> pd.DataFrame:
    """Rates by truth class, with explicit denominators."""
    rows = []
    for key, g in pp.groupby(["budget_unit", "budget", "policy", "rule"], observed=True):
        unit, budget, policy, rule = key
        h = g[g.label == "harmful"]
        u = g[g.label == "useful"]
        n = g[g.label == "neutral"]
        tol = g[g.band == "inside"]
        rows.append({
            "budget_unit": unit, "budget": budget, "policy": policy, "rule": rule,
            "n_harmful": len(h), "n_useful": len(u), "n_neutral": len(n),
            "detect": h.reject.mean(), "false_accept": h.accept.mean(), "harm_hold": h.hold.mean(),
            "useful_accept": u.accept.mean(), "false_reject": u.reject.mean(), "useful_hold": u.hold.mean(),
            "neutral_alarm": n.reject.mean(), "tolerated_alarm": tol.reject.mean(),
            "correct": g.correct.mean(),
            "coverage": g.covers.mean(),
            "cost_all": g.cost.mean(), "cost_harmful": h.cost.mean(),
            "tasks_all": g.n_tasks.mean(), "tasks_harmful": h.n_tasks.mean(),
            "bias_harmful": (h.delta_hat - h.delta_true).mean(),
            "ratio_harmful": (h.delta_hat / h.delta_true).median(),
        })
    return pd.DataFrame(rows)


def strata(pp: pd.DataFrame, policy: str = "random", unit: str = "tasks") -> pd.DataFrame:
    """Accept/reject/hold by decline band for one policy."""
    sub = pp[(pp.policy == policy) & (pp.budget_unit == unit) & pp.band.isin(BANDS)]
    out = sub.groupby(["rule", "band", "budget"], observed=True).agg(
        accept=("accept", "mean"), reject=("reject", "mean"), hold=("hold", "mean"),
        n_cases=("pair_id", "nunique"),
    ).reset_index()
    return out


# ---------------------------------------------------------------------------
# Exact verdict probabilities under uniform random sampling
# ---------------------------------------------------------------------------


def exact_random(
    pairs: pd.DataFrame,
    budgets: list[int],
    margin: float = 0.02,
    z: float = z_for(),
    fpc: bool = True,
    fixed_bounds: dict | None = None,
) -> pd.DataFrame:
    """Exact single-audit probabilities for a uniform random sample of ``k`` tasks.

    With ``G`` gains, ``L`` losses and ``O`` other tasks, the sampled counts
    follow a multivariate hypergeometric distribution, so verdict probabilities
    and interval coverage can be summed exactly instead of estimated from
    repetitions. With ``fpc=False`` the interval omits the finite-population
    correction as a sensitivity check, without modelling execution noise.
    """
    from scipy.special import gammaln
    from .boundary import score

    from .decision import decide_arrays, half_width

    def log_choose(n, k):
        return gammaln(n + 1) - gammaln(k + 1) - gammaln(n - k + 1)

    rows = []
    for pair in pairs.itertuples():
        N, G, L = int(pair.n_tasks), int(pair.n_gain), int(pair.n_loss)
        O = N - G - L
        g = np.arange(G + 1)[:, None]
        l = np.arange(L + 1)[None, :]
        for k in budgets:
            rest = k - g - l
            valid = (rest >= 0) & (rest <= O)
            gg = np.broadcast_to(g, valid.shape)[valid]
            ll = np.broadcast_to(l, valid.shape)[valid]
            logp = (log_choose(G, gg) + log_choose(L, ll)
                    + log_choose(O, k - gg - ll) - log_choose(N, k))
            p = np.exp(logp)
            n = np.full(gg.shape, k)
            population = N if fpc else 10**12
            hw = half_width(gg, ll, n, population, z)
            covers = np.where(hw == 0, (gg - ll) * N == pair.net * k,
                              np.abs((gg - ll) / k - pair.net / N) <= hw)
            for rule in (("boundary",) if fixed_bounds is not None else ("point", "ci")):
                if rule == "boundary":
                    if as_fraction(margin) != Fraction(1, 50):
                        raise ValueError("boundary calibration requires the 2 pp margin")
                    lo, hi = fixed_bounds[k]
                    rank = score(gg, ll, k)
                    dec = np.where(rank < lo, "reject", np.where(rank > hi, "accept", "inconclusive"))
                else:
                    dec = decide_arrays(gg - ll, n, hw, margin, rule)
                rows.append({
                    "budget_unit": "tasks", "budget": float(k), "policy": "random",
                    "rule": rule, "pair_id": pair.pair_id,
                    "reject": float(p[dec == "reject"].sum()),
                    "accept": float(p[dec == "accept"].sum()),
                    "hold": float(p[dec == "inconclusive"].sum()),
                    "covers": None if rule == "boundary" else float(p[covers].sum()),
                    "delta_hat": float(pair.net / N),
                    "n_tasks": float(k),
                })
    return pd.DataFrame(rows)


def exact_random_sequential(
    outcomes: pd.DataFrame,
    pairs: pd.DataFrame,
    task_cost: np.ndarray,
    looks: np.ndarray,
    z: float | None,
    margin: float = 0.02,
    cutoffs: dict | None = None,
    rank_grids: dict | None = None,
) -> pd.DataFrame:
    """Exact verdict probabilities and expected cost of a sequential random audit.

    A prefix of a uniformly random ordering is a sample drawn without
    replacement, and the stopping rule depends only on the numbers of gains and
    losses seen so far. A forward recursion over those counts, one draw at a
    time, therefore gives the probability of each verdict and the expected
    number of tasks exactly. Within an outcome class every task is equally
    likely to be drawn, so the expected cost uses class-mean costs.
    """
    from .decision import decide_arrays, half_width
    from .boundary import score

    if cutoffs is not None and (as_fraction(margin) != Fraction(1, 50)
                                or list(cutoffs) != list(looks)):
        raise ValueError("boundary schedule or margin mismatch")

    population = len(outcomes)
    paired_cost = 2.0 * np.asarray(task_cost, dtype=float)
    rows = []
    for pair in pairs.itertuples():
        d = (outcomes[pair.cand_id].to_numpy().astype(np.int64)
             - outcomes[pair.base_id].to_numpy().astype(np.int64))
        G, L = int((d == 1).sum()), int((d == -1).sum())
        O = population - G - L
        unit = [float(paired_cost[mask].mean()) if mask.any() else 0.0
                for mask in (d == 1, d == -1, d == 0)]
        g = np.broadcast_to(np.arange(G + 1)[:, None], (G + 1, L + 1))
        l = np.broadcast_to(np.arange(L + 1)[None, :], (G + 1, L + 1))
        live = np.zeros((G + 1, L + 1))
        live[0, 0] = 1.0
        out = dict.fromkeys(("reject", "accept", "hold", "n_tasks", "cost_usd",
                             "completion_cost"), 0.0)
        drawn = 0
        for j, k in enumerate(int(x) for x in looks):
            while drawn < k:
                left = population - drawn
                step = live * np.clip(O - (drawn - g - l), 0, None) / left
                step[1:, :] += (live * (G - g))[:-1, :] / left
                step[:, 1:] += (live * (L - l))[:, :-1] / left
                live, drawn = step, drawn + 1
            n = np.full(live.shape, k)
            if cutoffs is None:
                dec = decide_arrays(g - l, n, half_width(g, l, n, population, z), margin, "ci")
            else:
                lower, upper = cutoffs[k]
                rank = (score(g, l, k) if rank_grids is None else
                        rank_grids[k][np.minimum(g, k), np.minimum(l, k)])
                dec = np.where(rank < lower, "reject",
                               np.where(rank > upper, "accept", "inconclusive"))
            stop = (dec != "inconclusive") | (j == len(looks) - 1)
            mass = np.where(stop, live, 0.0)
            out["reject"] += float(live[dec == "reject"].sum())
            out["accept"] += float(live[dec == "accept"].sum())
            out["hold"] += float(mass[dec == "inconclusive"].sum())
            out["n_tasks"] += k * float(mass.sum())
            spent = g * unit[0] + l * unit[1] + (k - g - l) * unit[2]
            out["cost_usd"] += float((mass * spent).sum())
            # If holds trigger a census, retain the tasks already paid for.
            out["completion_cost"] += float((mass * np.where(
                dec == "inconclusive", paired_cost.sum(), spent)).sum())
            live = np.where(stop, 0.0, live)
        rows.append({"pair_id": pair.pair_id, "policy": "random", **out})
    return pd.DataFrame(rows)


def masking_null(
    outcomes: pd.DataFrame,
    pairs: pd.DataFrame,
    tasks: pd.DataFrame,
    margin: float = 0.02,
    min_repo_tasks: int = 10,
    draws: int = 10000,
    seed: int = 0,
) -> dict:
    """Is a repository-level decline behind a non-negative average more than chance?

    For comparisons with a non-negative suite effect, count those where some
    repository with at least ``min_repo_tasks`` tasks declines by more than the
    margin, then compare with the count obtained after shuffling task
    differences across repositories jointly for all comparisons.
    """
    repo = tasks.set_index("instance_id").loc[outcomes.index, "repo"].to_numpy()
    _, inv = np.unique(repo, return_inverse=True)
    sizes = np.bincount(inv)
    keep = sizes >= min_repo_tasks

    def flagged(d: np.ndarray) -> tuple[bool, float]:
        sums = np.bincount(inv, weights=d, minlength=len(sizes))
        means = sums / sizes
        return bool((means[keep] < -margin).any()), float(sums[keep].min())

    rng = np.random.default_rng(seed)
    observed, small, null = 0, 0, np.zeros(draws)
    subset = pairs[pairs.net >= 0]
    matrix = (outcomes[subset.cand_id].to_numpy(dtype=np.int64)
              - outcomes[subset.base_id].to_numpy(dtype=np.int64))
    for d in matrix.T:
        hit, worst = flagged(d)
        observed += hit
        small += hit and worst >= -2
    indices = [np.flatnonzero(inv == j) for j in np.flatnonzero(keep)]
    for i in range(draws):
        order = rng.permutation(len(matrix))
        hits = np.zeros(len(subset), dtype=bool)
        for idx in indices:
            hits |= matrix[order[idx]].sum(axis=0) < -margin * len(idx)
        null[i] = hits.sum()
    return {
        "n_nonnegative": int(len(subset)),
        "observed": int(observed),
        "null_mean": float(null.mean()),
        "null_lo": float(np.percentile(null, 2.5)),
        "null_hi": float(np.percentile(null, 97.5)),
        "draws": draws,
        "p": float((1 + (null >= observed).sum()) / (draws + 1)),
        "one_or_two_tasks": int(small),
    }


# ---------------------------------------------------------------------------
# Group-level inference
# ---------------------------------------------------------------------------


def sign_flip_p(group_means: np.ndarray) -> float:
    """Exact two-sided sign-flip p-value for the mean of group means."""
    x = np.asarray(group_means, dtype=float)
    x = x[np.isfinite(x)]
    g = len(x)
    if g == 0 or np.allclose(x, 0):
        return 1.0
    observed = abs(x.mean())
    total = 0
    extreme = 0
    chunk = 1 << min(g, 16)
    signs_low = np.array(list(product((1.0, -1.0), repeat=min(g, 16))))
    rest = g - min(g, 16)
    low = x[:min(g, 16)]
    high = x[min(g, 16):]
    low_sums = signs_low @ low
    if rest:
        for high_signs in product((1.0, -1.0), repeat=rest):
            sums = (low_sums + np.dot(high_signs, high)) / g
            extreme += int((np.abs(sums) >= observed - 1e-12).sum())
            total += chunk
    else:
        sums = low_sums / g
        extreme = int((np.abs(sums) >= observed - 1e-12).sum())
        total = len(sums)
    return extreme / total


def holm(pvalues: list[float]) -> list[float]:
    order = np.argsort(pvalues)
    m = len(pvalues)
    adjusted = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[idx]))
        adjusted[idx] = running
    return adjusted.tolist()


def contrast(
    pp: pd.DataFrame,
    policy_a: str,
    policy_b: str,
    budget: float,
    metric: str,
    population: str,
    unit: str = "tasks",
    rule: str = "ci",
    n_boot: int = 4000,
    seed: int = 3,
) -> dict:
    """Difference in a per-comparison metric between two policies.

    ``population`` is ``"all"`` (every comparison) or ``"harmful"``.
    """
    sub = pp[(pp.budget_unit == unit) & (pp.budget == budget) & (pp.rule == rule)
             & pp.policy.isin([policy_a, policy_b])]
    if population == "harmful":
        sub = sub[sub.label == "harmful"]
    wide = sub.pivot_table(index=["pair_id", "model"], columns="policy", values=metric,
                           observed=True).dropna().reset_index()
    diff = wide[policy_a] - wide[policy_b]
    by_group = pd.DataFrame({"model": wide.model, "diff": diff}).groupby("model", observed=True)["diff"]
    means = by_group.mean()
    rng = np.random.default_rng(seed)
    groups = means.index.to_numpy()
    boot = rng.choice(means.to_numpy(), size=(n_boot, len(groups)), replace=True).mean(axis=1)
    logo = [float(means.drop(g).mean()) for g in groups] if len(groups) > 1 else [float(means.mean())]
    return {
        "a": policy_a, "b": policy_b, "budget": float(budget), "metric": metric,
        "population": population, "n_comparisons": int(len(diff)), "n_groups": int(len(groups)),
        "mean_a": float(wide[policy_a].mean()), "mean_b": float(wide[policy_b].mean()),
        "diff": float(diff.mean()),
        "group_diff": float(means.mean()),
        "ci_lo": float(np.percentile(boot, 2.5)), "ci_hi": float(np.percentile(boot, 97.5)),
        "logo_min": float(min(logo)), "logo_max": float(max(logo)),
        "p": sign_flip_p(means.to_numpy()),
    }


# ---------------------------------------------------------------------------
# Sequential audits
# ---------------------------------------------------------------------------


def summarize_sequential(seq: pd.DataFrame, labels: pd.DataFrame) -> pd.DataFrame:
    """Rates and mean cost per policy and threshold. Rows are single audits with
    a ``decision``, or exact per-comparison probabilities (``reject``,
    ``accept``, ``hold``) with expected tasks and cost."""
    work = seq.merge(labels[["pair_id", "label"]], on="pair_id", how="left")
    if "reject" not in work:
        work["reject"] = (work.decision == "reject").astype(float)
        work["accept"] = (work.decision == "accept").astype(float)
        work["hold"] = (work.decision == "inconclusive").astype(float)
    rows = []
    for (policy, threshold), g in work.groupby(["policy", "threshold"], observed=True):
        h = g[g.label == "harmful"]
        u = g[g.label == "useful"]
        neutral = g[g.label == "neutral"]
        rows.append({
            "policy": policy, "threshold": threshold,
            "detect": h.reject.mean(), "false_accept": h.accept.mean(), "harm_hold": h.hold.mean(),
            "false_reject": u.reject.mean(), "useful_hold": u.hold.mean(),
            "neutral_alarm": neutral.reject.mean(), "neutral_hold": neutral.hold.mean(),
            "useful_accept": u.accept.mean(), "neutral_accept": neutral.accept.mean(),
            "correct": float(np.where(g.label == "harmful", g.reject, g.accept).mean()),
            "tasks_all": g.n_tasks.mean(), "tasks_harmful": h.n_tasks.mean(),
            "cost_all": g.cost_usd.mean(), "cost_harmful": h.cost_usd.mean(),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Projections
# ---------------------------------------------------------------------------


def power_projection(
    pairs: pd.DataFrame,
    declines: list[float],
    margin: float = 0.02,
    population_size: int = 500,
) -> pd.DataFrame:
    """Projected sample for the interval gate to reject with 80% power.

    Assumes uniform random sampling without replacement, a normal
    approximation, and each comparison's observed per-task variance. These are
    projections for that design, not lower bounds for every audit.
    """
    rows = []
    for decline in declines:
        distance = decline - margin
        needs = []
        for pair in pairs.itertuples():
            n = pair.n_tasks
            flip = (pair.n_gain + pair.n_loss) / n
            var = max(flip - (pair.net / n) ** 2, 1e-6)
            needs.append(required_n(np.sqrt(var), distance, population_size))
        needs = np.asarray(needs)
        rows.append({
            "decline": decline,
            "distance": distance,
            "median_tasks": float(np.median(needs)),
            "p90_tasks": float(np.percentile(needs, 90)),
        })
    return pd.DataFrame(rows)
