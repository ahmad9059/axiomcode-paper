"""Scheduled test of the expected paired difference under iid task draws."""
from fractions import Fraction
from math import comb

import numpy as np

from .boundary import score


def iid_critical_values(looks, alpha=Fraction(1, 20)):
    """Uniform tail control over the whole continuous multinomial null.

    At mean -0.02 every law mixes A=(0,.02,.98) and B=(.49,.51,0)
    in (gain, loss, tie) order. Conditional on j B draws, gain count g is
    Bin(j,.49); the A loss count x is independently Bin(k-j,.02). Bounding
    every conditional tail bounds their mixture for every mixing weight.
    """
    looks = tuple(looks)
    if not looks or sorted(set(looks)) != list(looks) or min(looks) < 1 or not 0 < alpha < 1:
        raise ValueError("invalid iid look schedule or error rate")
    result = {}
    for k in looks:
        limit = int(Fraction(alpha) * 100**k / (2*len(looks)))
        ranks = score(np.arange(k+1)[:, None], np.arange(k+1)[None, :], k).tolist()
        lo = hi = 0
        for j in range(k+1):
            m = k-j
            weights = [comb(m, x)*2**x*98**(m-x) for x in range(m+1)]
            mass = {}
            for g in range(j+1):
                w = comb(j, g)*49**g*51**(j-g)
                for x, v in enumerate(weights):
                    r = ranks[g][j-g+x]
                    if r < lo or r > hi:
                        mass[r] = mass.get(r, 0) + w*v
            for sign in (-1, 1):
                total = 0
                for r in sorted(mass, reverse=sign > 0):
                    if sign*r <= 0:
                        break
                    total += mass[r]
                    if total > limit:
                        lo, hi = min(lo, r), max(hi, r)
                        break
        result[k] = (lo, hi)
    return result


def iid_verdict(p_gain, p_loss, bounds):
    """Multinomial path probabilities. There is no census for this target."""
    tie = 1 - p_gain - p_loss
    if min(p_gain, p_loss, tie) < -1e-14:
        raise ValueError("invalid outcome probabilities")
    cap = max(bounds)
    live = np.ones((1, 1))
    reject = accept = tasks = 0.0
    for k in range(1, cap+1):
        step = np.zeros((k+1, k+1))
        step[1:, :-1] = live*p_gain
        step[:-1, 1:] += live*p_loss
        step[:-1, :-1] += live*max(0, tie)
        live = step
        if k in bounds:
            lo, hi = bounds[k]
            r = score(np.arange(k+1)[:, None], np.arange(k+1)[None, :], k)
            fail = float(live[r < lo].sum())
            passed = float(live[r > hi].sum())
            reject += fail
            accept += passed
            tasks += k*(fail + passed)
            live[(r < lo) | (r > hi)] = 0
    hold = float(live.sum())
    return dict(reject=reject, accept=accept, hold=hold, tasks=tasks+cap*hold)
