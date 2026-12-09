"""Estimation and accept/reject gates.

The auditor observes paired outcomes ``d_i = y_i^candidate - y_i^base`` on the
``k`` tasks it paid for and must decide whether the update is safe to ship.

The interval used here is Newcombe's hybrid score interval for a difference of
paired proportions \citep{newcombe1998interval}.  It matters for this
application: a naive normal interval collapses to zero width when a small
sample happens to contain only tasks that both versions resolve, which turns an
uninformative sample into a confident acceptance.  The score interval stays
wide, so a correct gate reports ``inconclusive`` instead of guessing.

Two gates are compared:

``point``
    Accept unless the point estimate is below ``-margin``.  This is what a team
    does when it reads a dashboard and compares two numbers.

``ci``
    Three-way gate.  Reject only when the upper bound is still below
    ``-margin`` (positive evidence of material harm); accept only when the lower
    bound is above ``-margin``; otherwise report *inconclusive*.  This is the
    gate a cautious CI check should use, and it makes the cost of small budgets
    visible instead of hiding it behind a point estimate.

Both gates see the same estimate, so differences come from the decision rule,
not from the statistics.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import numpy as np


class Decision(str, Enum):
    ACCEPT = "accept"
    REJECT = "reject"
    INCONCLUSIVE = "inconclusive"


@dataclass(frozen=True)
class Estimate:
    delta: float
    lo: float
    hi: float
    n: int
    cost_usd: float

    @property
    def se(self) -> float:
        """Approximate standard error implied by the interval (for reporting)."""
        return (self.hi - self.lo) / (2 * 1.96)


def wilson(p: float, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion."""
    if n == 0:
        return (0.0, 1.0)
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return (max(0.0, centre - half), min(1.0, centre + half))


def paired_interval(
    n_gain: int,
    n_loss: int,
    n: int,
    z: float = 1.96,
    population_size: int | None = None,
) -> tuple[float, float, float]:
    """Newcombe hybrid score interval for a paired difference of proportions.

    When ``population_size`` is given the interval is scaled by the finite
    population correction ``sqrt(1 - n/N)``, because the audit target is the
    mean over a fixed suite. At a census the interval collapses to the observed
    difference, which is the correct answer when every task has been run.
    """
    if n == 0:
        return (0.0, -1.0, 1.0)
    p_gain = n_gain / n
    p_loss = n_loss / n
    delta = p_gain - p_loss
    l_gain, u_gain = wilson(p_gain, n, z)
    l_loss, u_loss = wilson(p_loss, n, z)
    lower = delta - np.sqrt((p_gain - l_gain) ** 2 + (u_loss - p_loss) ** 2)
    upper = delta + np.sqrt((u_gain - p_gain) ** 2 + (p_loss - l_loss) ** 2)
    if population_size is not None:
        correction = float(np.sqrt(max(1.0 - n / population_size, 0.0)))
        lower = delta - (delta - lower) * correction
        upper = delta + (upper - delta) * correction
    return (float(delta), float(max(-1.0, lower)), float(min(1.0, upper)))


def estimate(
    diffs: np.ndarray,
    costs: np.ndarray | None = None,
    z: float = 1.96,
    population_size: int | None = None,
) -> Estimate:
    n = int(len(diffs))
    if n == 0:
        return Estimate(0.0, -1.0, 1.0, 0, 0.0)
    n_gain = int(np.sum(diffs > 0))
    n_loss = int(np.sum(diffs < 0))
    delta, lo, hi = paired_interval(n_gain, n_loss, n, z, population_size)
    cost = float(np.sum(costs)) if costs is not None else 0.0
    return Estimate(delta, lo, hi, n, cost)


def decide(est: Estimate, margin: float, rule: str = "ci") -> Decision:
    """Apply a decision rule to an estimate.

    ``margin`` is the smallest regression the team cares about, as a positive
    fraction (e.g. 0.02 for two percentage points).
    """
    if rule == "point":
        return Decision.REJECT if est.delta <= -margin else Decision.ACCEPT

    if rule == "ci":
        if est.hi < -margin:
            return Decision.REJECT
        if est.lo > -margin:
            return Decision.ACCEPT
        return Decision.INCONCLUSIVE

    if rule == "ci_symmetric":
        if est.hi < -margin:
            return Decision.REJECT
        if est.lo > margin:
            return Decision.ACCEPT
        return Decision.INCONCLUSIVE

    raise ValueError(f"unknown decision rule: {rule}")


def required_n(
    sd: float,
    margin: float,
    population_size: int | None = None,
    alpha: float = 0.05,
    power: float = 0.8,
) -> float:
    """Tasks needed to detect a ``margin``-sized paired difference.

    With ``population_size`` the sampling is without replacement from a finite
    suite and the finite population correction applies. At the census the
    required sample converges to the population size: a suite mean is known
    exactly once every task has run.
    """
    z_alpha = {0.05: 1.96, 0.01: 2.576, 0.10: 1.645}[alpha]
    z_power = {0.8: 0.8416, 0.9: 1.2816, 0.95: 1.645}[power]
    z = z_alpha + z_power
    if population_size is None:
        return (z * sd / margin) ** 2
    numerator = population_size * z * z * sd * sd
    denominator = population_size * margin * margin + z * z * sd * sd
    return numerator / denominator
