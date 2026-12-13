"""Distribution-free gate for a random permutation of a fixed ternary suite.

The score increases with each observation, holding the others fixed. Thus
the largest upper-tail error among harmful populations occurs at the last
harmful net count; the lower-tail analogue uses the first non-harmful net.
We enumerate the nuisance count (total discordances) at both boundaries.
"""
from fractions import Fraction
from math import comb

import numpy as np


def score(g, l, k):
    """Integer ordering for the 2 pp margin. All inputs are counts."""
    gap = 50 * (g - l) + k
    return np.sign(gap) * ((1000 * gap**2) // (50 * (g + l) + k))


def critical_values(population, looks, alpha=Fraction(1, 20)):
    """Return strict (reject-below, accept-above) cutoffs indexed by look.

    Use integer combinatorial weights, including whole ties. Each direction
    receives alpha/2 over the schedule. No corpus outcomes enter the gate.
    """
    looks = tuple(int(k) for k in looks)
    if not looks or not 0 < alpha < 1 or not 0 < min(looks) <= max(looks) <= population:
        raise ValueError("invalid look schedule or error rate")
    tail = Fraction(alpha) / (2 * len(looks))
    choose = [[comb(m, j) for j in range(m + 1)] for m in range(population + 1)]
    last_harmful = (-population) // 50
    result = {}
    for k in looks:
        limit = choose[population][k] * tail
        ranks = score(np.arange(k + 1)[:, None], np.arange(k + 1)[None, :], k).tolist()
        cutoffs = []
        for direction, net in ((-1, last_harmful + 1), (1, last_harmful)):
            cutoff = 0
            for G in range((population + net) // 2 + 1):
                L = G - net
                O = population - G - L
                mass = {}
                for g in range(max(0, k - L - O), min(G, k) + 1):
                    for l in range(max(0, k - g - O), min(L, k - g) + 1):
                        rank = direction * ranks[g][l]
                        if rank > cutoff:
                            weight = choose[G][g] * choose[L][l] * choose[O][k - g - l]
                            mass[rank] = mass.get(rank, 0) + weight
                total = 0
                for rank in sorted(mass, reverse=True):
                    total += mass[rank]
                    if total > limit:
                        cutoff = rank
                        break
            cutoffs.append(direction * cutoff)
        result[k] = tuple(cutoffs)
    return result
