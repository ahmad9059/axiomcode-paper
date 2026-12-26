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


def wald_ranks(k):
    """Dense signed ranks of the paired Wald statistic at a fixed look.

    Omit positive factors constant at k. Order by signed squared distance
    divided by the adjusted variance numerator, preserving rational ties.
    """
    values = {}
    for g in range(k+1):
        for l in range(k-g+1):
            d = g-l
            gap = 50*d+k
            values[g, l] = Fraction(gap*abs(gap), (k+2)*(g+l+1)-d*d)
    levels = sorted(set(values.values()) | {Fraction(0)})
    zero = levels.index(0)
    order = {v: i-zero for i, v in enumerate(levels)}
    ranks = np.zeros((k+1, k+1), dtype=int)
    for cell, v in values.items():
        ranks[cell] = order[v]
    return ranks


def critical_values(population, looks, alpha=Fraction(1, 20), *, rank_grids=None,
                    witnesses=None):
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
        ranks = (rank_grids[k] if rank_grids is not None else
                 score(np.arange(k + 1)[:, None], np.arange(k + 1)[None, :], k)).tolist()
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
            if witnesses is not None:
                # Revisit every composition at the final cutoff, including
                # those skipped by the running cutoff during calibration.
                best = -1
                for G in range((population + net) // 2 + 1):
                    L = G - net
                    O = population - G - L
                    weight = sum(
                        choose[G][g]*choose[L][l]*choose[O][k-g-l]
                        for g in range(max(0, k-L-O), min(G, k)+1)
                        for l in range(max(0, k-g-O), min(L, k-g)+1)
                        if direction*ranks[g][l] > cutoff
                    )
                    if weight > best:
                        best, gains, losses = weight, G, L
                assert best <= limit
                witnesses.append(dict(look=k, tail="accept" if direction > 0 else "reject",
                                      cutoff=direction*cutoff, gains=gains, losses=losses,
                                      numerator=best, denominator=choose[population][k],
                                      attained=best/choose[population][k]))
        result[k] = tuple(cutoffs)
    return result


def crossing(population, G, L, cutoffs, side, rank_grids=None):
    """Probability that a random ordering ever crosses one boundary.

    ``side`` is 1 for the acceptance cutoffs and -1 for the rejection cutoffs.
    Ignoring stops on the other side can only raise the result, so it bounds
    the wrong-verdict probability of the suite with G gains and L losses.
    """
    O = population - G - L
    g, l = np.arange(G + 1)[:, None], np.arange(L + 1)[None, :]
    live = np.zeros((G + 1, L + 1))
    live[0, 0] = 1.0
    total, last = 0.0, max(cutoffs)
    for k in range(1, last + 1):
        left = population - k + 1
        step = live * np.clip(O - (k - 1 - g - l), 0, None) / left
        step[1:] += (live * (G - g))[:-1] / left
        step[:, 1:] += (live * (L - l))[:, :-1] / left
        live = step
        if k in cutoffs:
            r = (score(g, l, k) if rank_grids is None else
                 rank_grids[k][np.minimum(g, k), np.minimum(l, k)])
            out = r > cutoffs[k][1] if side > 0 else r < cutoffs[k][0]
            total += float(live[out].sum())
            live = np.where(out, 0.0, live)
    return total
