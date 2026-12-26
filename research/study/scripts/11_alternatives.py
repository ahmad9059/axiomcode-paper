"""Post hoc: a schedule-wide calibration, and betting tests with the same error limit.

The scheduled gate bounds eight looks by a union bound. Here the per-look tail
of each side is raised until the largest probability of ever crossing that
side, over every boundary suite, reaches 2.5%. Orderings differ in how much of
the limit the union bound leaves unused, so only this version compares them at
equal error. The betting tests follow Waudby-Smith and Ramdas (2024, section 5)
for sampling without replacement; each side stops when its capital reaches 40.
Results arrive one by one or in batches of 50. A batch is replayed in shuffled
order, so the verdicts agree and only the task count is rounded up.
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from harness_audit.analysis import exact_random, exact_random_sequential, label_frame
from harness_audit.boundary import critical_values, crossing, wald_ranks

DATA = ROOT.parent / "data"
RES = DATA / "results"
N, CAP, LIMIT = 500, 400, 0.025
LOOKS = list(range(50, CAP + 1, 50))
SIMS = 4000
STRATEGIES = ("agrapa", "plugin", "horizon")


@lru_cache(maxsize=1)
def wald_grids():
    return {k: wald_ranks(k) for k in LOOKS}


def calibrate(job):
    """Cutoffs for a per-look strict tail of 1/denominator."""
    denominator, wald = job
    grids = wald_grids() if wald else None
    return critical_values(N, LOOKS, alpha=Fraction(2 * len(LOOKS), denominator), rank_grids=grids)


def cross(job):
    G, L, cuts, side, wald = job
    grids = wald_grids() if wald else None
    return crossing(N, G, L, cuts, side, grids)


def worst(pool, cuts, side, wald=False):
    """Largest probability of crossing one side, over its 246 boundary suites."""
    net = -10 if side > 0 else -9
    jobs = [(G, G - net, cuts, side, wald) for G in range((N + net) // 2 + 1)]
    return max(pool.map(cross, jobs, chunksize=4))


def spend(pool, side, wald):
    """Smallest denominator whose worst crossing probability meets the limit."""
    def attempt(d):
        cuts = pool.submit(calibrate, (d, wald)).result()
        return cuts, worst(pool, cuts, side, wald)

    low, high = 20, 2 * len(LOOKS) * 20      # 1/20 violates the limit, 1/320 meets it
    assert attempt(low)[1] > LIMIT
    cuts, union = attempt(high)
    best = union
    while high - low > 1:
        mid = (low + high) // 2
        trial, p = attempt(mid)
        if p <= LIMIT - 1e-9:
            high, cuts, best = mid, trial, p
        else:
            low = mid
    index = 1 if side > 0 else 0
    return dict(denominator=high, union_worst=union, worst=best,
                cutoffs={k: int(v[index]) for k, v in cuts.items()})


def betting(d, rng, strategy, price=None, trunc=0.75, sims=SIMS, cap=CAP, level=LIMIT):
    """Stopping probabilities for one vector of paired differences."""
    n = len(d)
    order = rng.permuted(np.tile(np.arange(n), (sims, 1)), axis=1)[:, :cap]
    x = (d[order] + 1) / 2
    paid = 2 * np.cumsum((np.ones(n) if price is None else price)[order], axis=1)
    total = np.zeros(sims)            # sum of x before the current draw
    square = np.full(sims, 0.25)      # running variance numerator
    log_up, log_down = np.zeros(sims), np.zeros(sims)
    stop = np.full(sims, cap)
    verdict = np.zeros(sims, dtype=int)
    bar = np.log(1 / level)
    for t in range(1, cap + 1):
        mean, var = (0.5 + total) / t, square / t
        for side, net in ((1, -10), (-1, -9)):
            m = np.clip(((net + n) / 2 - total) / (n - t + 1), 1e-12, 1 - 1e-12)
            room = trunc / (m if side > 0 else 1 - m)
            if strategy == "agrapa":
                gap = side * (mean - m)
                bet = np.clip(gap / (var + gap**2), 0, room)
            else:
                scale = cap if strategy == "horizon" else t * np.log(1 + t)
                bet = np.minimum(np.sqrt(2 * bar / (var * scale)), room)
            gain = np.log1p(side * bet * (x[:, t - 1] - m))
            if side > 0:
                log_up += gain
            else:
                log_down += gain
        total += x[:, t - 1]
        square += (x[:, t - 1] - (0.5 + total) / (t + 1)) ** 2
        fresh = verdict == 0
        for side, capital in ((1, log_up), (-1, log_down)):
            hit = fresh & (verdict == 0) & (capital >= bar)
            verdict[hit], stop[hit] = side, t
    return dict(reject=float((verdict < 0).mean()), accept=float((verdict > 0).mean()),
                hold=float((verdict == 0).mean()), n_tasks=float(stop.mean()),
                cost_usd=float(paid[np.arange(sims), stop - 1].mean()),
                batch_tasks=float((-(-stop // 50) * 50).mean()))


def bet_pair(job):
    pair_id, d, seed, price = job
    return [dict(pair_id=pair_id, rule=f"bet_{s}", **betting(d, np.random.default_rng([seed, i]), s, price))
            for i, s in enumerate(STRATEGIES)]


def classes(frame):
    out = {}
    for label in ("all", "harmful", "useful", "neutral"):
        part = frame if label == "all" else frame[frame.label == label]
        wrong = np.where(part.label == "harmful", part.accept, part.reject)
        out[label] = dict(part[["reject", "accept", "hold", "n_tasks", "completed_tasks",
                               "batch_tasks", "cost_usd"]].mean(),
                          worst_error=float(wrong.max()))
    return out


def main():
    pairs = pd.read_csv(DATA / "corpus/pairs.csv")
    outcomes = pd.read_parquet(DATA / "corpus/outcomes.parquet")
    tasks = pd.read_csv(DATA / "corpus/tasks.csv").set_index("instance_id")
    price = tasks.loc[outcomes.index, "cost_median_usd"].to_numpy()
    result = {}
    with ProcessPoolExecutor(os.cpu_count()) as pool:
        with ThreadPoolExecutor(4) as threads:
            tasks_ = {(name, side): threads.submit(spend, pool, side, name == "wald")
                      for name in ("score_r", "wald") for side in (1, -1)}
            for name in ("score_r", "wald"):
                up, down = tasks_[name, 1].result(), tasks_[name, -1].result()
                result[name] = dict(accept=up, reject=down, cutoffs={
                    str(k): [down["cutoffs"][k], up["cutoffs"][k]] for k in LOOKS})
                print(name, {side: {k: v for k, v in result[name][side].items() if k != "cutoffs"}
                             for side in ("accept", "reject")}, flush=True)
        jobs = [(p.pair_id, (outcomes[p.cand_id].to_numpy().astype(int)
                             - outcomes[p.base_id].to_numpy().astype(int)), i, price)
                for i, p in enumerate(pairs.itertuples())]
        rows = [r for block in pool.map(bet_pair, jobs) for r in block]
    frames = [pd.DataFrame(rows)]
    for name, wald in (("score_r", False), ("wald", True)):
        cuts = {int(k): tuple(v) for k, v in result[name]["cutoffs"].items()}
        grids = wald_grids() if wald else None
        paths = exact_random_sequential(outcomes, pairs, price, LOOKS, None,
                                        cutoffs=cuts, rank_grids=grids)
        frames.append(paths.assign(rule=f"joint_{name}"))
    fixed = json.loads((RES / "gate.json").read_text())["fixed"]
    k = int(fixed["tasks"])
    single = exact_random(pairs, [k], fixed_bounds={k: fixed["cutoffs"][str(k)]})
    frames.append(single[["pair_id", "reject", "accept", "hold", "n_tasks"]].assign(rule="fixed"))
    table = pd.concat(frames, ignore_index=True).merge(label_frame(pairs), on="pair_id")
    table["completed_tasks"] = table.n_tasks + (N - np.where(table.rule == "fixed", k, CAP)) * table.hold
    table["batch_tasks"] = table.batch_tasks.fillna(table.n_tasks)
    cols = ["rule", "pair_id", "label", "reject", "accept", "hold", "n_tasks", "completed_tasks",
            "batch_tasks", "cost_usd"]
    table[cols].to_csv(RES / "alternatives_pairs.csv", index=False)
    result["rules"] = {rule: classes(g) for rule, g in table.groupby("rule")}
    for rule, c in result["rules"].items():
        print(rule, {k: [round(float(v[x]), 4) for x in ("reject", "accept", "hold", "n_tasks",
                                                "completed_tasks", "batch_tasks")] for k, v in c.items()})
    (RES / "alternatives.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
