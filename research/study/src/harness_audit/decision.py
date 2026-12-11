"""Estimation and accept/reject gates.

The auditor runs base and candidate on the ``n`` tasks it paid for and records,
for each task, one of four outcomes: both resolve (``a``), only the candidate
resolves (``gain``), only the base resolves (``loss``), or neither (``d``). The
quantity of interest is the suite mean of the paired difference,
``Delta = (gains - losses) / N`` over all ``N`` tasks.

Interval
--------
We use a Wald interval for a paired difference, centred at the sample
difference ``(gain - loss) / n``, with the standard error of the Agresti--Min
"Wald+2" interval (0.5 added to each cell), multiplied by the finite population
correction ``sqrt((N - n) / (N - 1))``:

    se = sqrt(gain* + loss* - (gain* - loss*)^2 / n*) / n*
    gain* = gain + 0.5, loss* = loss + 0.5, n* = n + 2

The variance term is the correct one for paired data,
``(p_g + p_l - (p_g - p_l)^2) / n``; the pseudo-counts keep it positive when the
sample contains no discordant tasks. Centring at the unadjusted difference makes
the interval collapse to the exact suite effect at a census, which keeps the
gate consistent with the ground-truth label when every task has been run.
``tests/test_harness_audit.py`` checks coverage under uniform sampling without
replacement.

The interval is calibrated only when tasks are a uniform random sample. Ranked
selection policies estimate the mean over the tasks they chose, not the suite
mean; we report their coverage instead of assuming it.

Decisions are made in exact integer arithmetic so that a decline of exactly the
margin is classified the same way regardless of floating-point rounding.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from fractions import Fraction

import numpy as np
from scipy.stats import norm


class Decision(str, Enum):
    ACCEPT = "accept"
    REJECT = "reject"
    INCONCLUSIVE = "inconclusive"


def as_fraction(margin: float | Fraction) -> Fraction:
    """Exact rational form of a margin given as a decimal (0.02 -> 1/50)."""
    if isinstance(margin, Fraction):
        return margin
    return Fraction(margin).limit_denominator(100_000)


def z_for(alpha: float = 0.05, looks: int = 1) -> float:
    """Two-sided normal quantile, Bonferroni-adjusted for ``looks`` analyses."""
    return float(norm.ppf(1 - alpha / (2 * looks)))


@dataclass(frozen=True)
class Estimate:
    net: int          # gains minus losses in the sample
    n: int            # tasks in the sample
    half_width: float # interval half-width (0 at a census)
    cost_usd: float
    covers: bool | None = None  # whether the interval contains the suite effect

    @property
    def delta(self) -> float:
        return self.net / self.n if self.n else 0.0

    @property
    def lo(self) -> float:
        return self.delta - self.half_width

    @property
    def hi(self) -> float:
        return self.delta + self.half_width


def half_width(
    gain: np.ndarray | int,
    loss: np.ndarray | int,
    n: np.ndarray | int,
    population: int,
    z: float = 1.96,
) -> np.ndarray:
    """Half-width of the paired interval, vectorised over samples."""
    gain = np.asarray(gain, dtype=float)
    loss = np.asarray(loss, dtype=float)
    n = np.asarray(n, dtype=float)
    g = gain + 0.5
    l = loss + 0.5
    m = n + 2.0
    var_num = np.maximum(g + l - (g - l) ** 2 / m, 0.0)
    se = np.sqrt(var_num) / m
    fpc = np.sqrt(np.clip((population - n) / (population - 1), 0.0, 1.0))
    hw = z * se * fpc
    return np.where(n > 0, hw, np.inf)


def decide_arrays(
    net: np.ndarray,
    n: np.ndarray,
    hw: np.ndarray,
    margin: float | Fraction,
    rule: str,
) -> np.ndarray:
    """Vectorised gate. Returns an array of decision strings.

    The harm label is ``Delta <= -margin``. The point gate rejects when the
    estimate satisfies the same inequality; the interval gate rejects when the
    whole interval does, accepts when the whole interval lies above
    ``-margin``, and holds otherwise. Both comparisons are exact in the
    estimate: ``gap = net/n + margin`` is evaluated with integers.
    """
    m = as_fraction(margin)
    net = np.asarray(net, dtype=np.int64)
    n = np.asarray(n, dtype=np.int64)
    hw = np.asarray(hw, dtype=float)
    gap_num = net * m.denominator + m.numerator * n       # sign of net/n + margin
    gap_den = n * m.denominator
    with np.errstate(divide="ignore", invalid="ignore"):
        gap = np.where(gap_den > 0, gap_num / np.where(gap_den > 0, gap_den, 1), 0.0)

    out = np.full(net.shape, Decision.INCONCLUSIVE.value, dtype=object)
    empty = n <= 0
    if rule == "point":
        out[:] = np.where(gap_num <= 0, Decision.REJECT.value, Decision.ACCEPT.value)
        out[empty] = Decision.INCONCLUSIVE.value
        return out

    if rule != "ci":
        raise ValueError(f"unknown decision rule: {rule}")
    exact = hw == 0
    reject = np.where(exact, gap_num <= 0, gap + hw <= 0)
    accept = np.where(exact, gap_num > 0, gap - hw > 0)
    out[reject & ~empty] = Decision.REJECT.value
    out[accept & ~empty] = Decision.ACCEPT.value
    return out


def estimate(
    outcome_codes: np.ndarray,
    costs: np.ndarray | None = None,
    population: int = 500,
    z: float = 1.96,
    true_delta: Fraction | None = None,
) -> Estimate:
    """Estimate from per-task outcome codes (0 neither, 1 loss, 2 gain, 3 both)."""
    codes = np.asarray(outcome_codes)
    n = int(codes.size)
    if n == 0:
        return Estimate(0, 0, float("inf"), 0.0, None)
    counts = np.bincount(codes, minlength=4)
    gain, loss = int(counts[2]), int(counts[1])
    hw = float(half_width(gain, loss, n, population, z))
    cost = float(np.sum(costs)) if costs is not None else 0.0
    covers = None
    if true_delta is not None:
        d = Fraction(gain - loss, n)
        covers = bool(abs(float(d - true_delta)) <= hw) if hw > 0 else d == true_delta
    return Estimate(gain - loss, n, hw, cost, covers)


def decide(est: Estimate, margin: float | Fraction, rule: str = "ci") -> Decision:
    value = decide_arrays(
        np.array([est.net]), np.array([est.n]), np.array([est.half_width]), margin, rule
    )[0]
    return Decision(value)


def is_harmful(net: int, n: int, margin: float | Fraction) -> bool:
    """Exact ground-truth label: ``net / n <= -margin``."""
    m = as_fraction(margin)
    return net * m.denominator + m.numerator * n <= 0


def is_useful(net: int, n: int, margin: float | Fraction) -> bool:
    m = as_fraction(margin)
    return net * m.denominator - m.numerator * n >= 0


def required_n(
    sd: float,
    distance: float,
    population_size: int | None = None,
    z_alpha: float = 1.96,
    z_power: float = 0.8416,
) -> float:
    """Approximate sample size for the interval gate to reject with given power.

    ``distance`` is how far the true decline lies beyond the margin. The
    calculation assumes uniform random sampling without replacement and a
    normal approximation with per-task standard deviation ``sd``. It is a
    projection for that design, not a lower bound for every possible audit.
    """
    z = z_alpha + z_power
    if distance <= 0:
        return float(population_size) if population_size else float("inf")
    if population_size is None:
        return (z * sd / distance) ** 2
    num = population_size * z * z * sd * sd
    den = (population_size - 1) * distance * distance + z * z * sd * sd
    return num / den
