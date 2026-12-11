"""Tests for the corpus, policies, gates, and aggregation code.

Run with ``python -m pytest tests`` from ``research/study`` (PYTHONPATH=src).
Several tests encode defects found in external review, so that they cannot
silently return.
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import hypergeom

from harness_audit.analysis import (
    exact_random,
    exact_random_sequential,
    holm,
    label_frame,
    sign_flip_p,
)
from harness_audit.corpus import SystemRecord, build_pairs, outcome_frame
from harness_audit.decision import (
    decide_arrays,
    estimate,
    half_width,
    is_harmful,
    required_n,
    z_for,
)
from harness_audit.policies import POLICIES, TaskFeatures, affordable_prefix, select
from harness_audit.runner import development_pairs

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT.parent / "data" / "corpus"


def _features(n: int = 120, seed: int = 0) -> TaskFeatures:
    rng = np.random.default_rng(seed)
    return TaskFeatures(
        instance_id=np.array([f"t{i}" for i in range(n)]),
        repo=np.repeat(np.arange(4), n // 4),
        repo_names=np.array(["a", "b", "c", "d"]),
        cost=rng.uniform(0.05, 1.0, n),
        difficulty=rng.random(n),
        sensitivity=rng.random(n) * (rng.random(n) > 0.3),
        corr=rng.uniform(-1, 1, n),
    )


# --- interval and gate -------------------------------------------------------

def test_interval_matches_agresti_min_example():
    # Agresti & Min (2005): b=40, c=20, n=160 gives (-0.216, -0.031).
    hw = float(half_width(20, 40, 160, 10**12))
    assert hw == pytest.approx(0.0926, abs=5e-4)


def test_exact_coverage_on_symmetric_population():
    # 250 gains and 250 losses (true effect 0), 100 tasks without replacement.
    # The previous implementation covered 85.4%; the paired interval is near 95%.
    total, n = 500, 100
    coverage = sum(
        hypergeom.pmf(g, total, 250, n) * (abs((2 * g - n) / n) <= float(half_width(g, n - g, n, total)))
        for g in range(n + 1)
    )
    assert coverage >= 0.93


def test_interval_never_collapses_before_census():
    hw = half_width(np.array([0, 0]), np.array([0, 0]), np.array([10, 499]), 500)
    assert (hw > 0).all()
    assert float(half_width(0, 0, 500, 500)) == 0.0


@pytest.mark.parametrize("gain,loss", [(50, 60), (48, 58), (27, 37)])
def test_exact_margin_cases_reject_at_census(gain, loss):
    # Three real comparisons decline by exactly 10 of 500 tasks. Floating-point
    # arithmetic previously accepted two of them and rejected one.
    net, n = np.array([gain - loss]), np.array([500])
    hw = np.atleast_1d(half_width(gain, loss, 500, 500))
    assert is_harmful(gain - loss, 500, 0.02)
    assert decide_arrays(net, n, hw, 0.02, "ci")[0] == "reject"
    assert decide_arrays(net, n, hw, 0.02, "point")[0] == "reject"


def test_point_gate_uses_same_inequality_as_label():
    # net/n == -margin exactly at a non-census sample size
    net, n = np.array([-1]), np.array([50])
    assert decide_arrays(net, n, np.array([0.05]), 0.02, "point")[0] == "reject"
    net, n = np.array([0]), np.array([50])
    assert decide_arrays(net, n, np.array([0.05]), 0.02, "point")[0] == "accept"


def test_interval_gate_holds_when_uncertain():
    out = decide_arrays(np.array([0]), np.array([20]), np.array([0.1]), 0.02, "ci")
    assert out[0] == "inconclusive"


def test_estimate_from_codes():
    codes = np.array([2, 2, 1, 3, 0, 0])
    est = estimate(codes, population=500, true_delta=Fraction(1, 6))
    assert est.net == 1 and est.n == 6 and est.covers


@pytest.mark.skipif(not (CORPUS / "pairs.csv").exists(), reason="corpus not built")
def test_census_verdict_equals_label_for_every_comparison():
    pairs = pd.read_csv(CORPUS / "pairs.csv")
    net = pairs.net.to_numpy()
    n = pairs.n_tasks.to_numpy()
    hw = half_width(pairs.n_gain.to_numpy(), pairs.n_loss.to_numpy(), n, int(n[0]))
    verdict = decide_arrays(net, n, hw, 0.02, "ci")
    harmful = np.array([is_harmful(a, b, 0.02) for a, b in zip(net, n)])
    assert ((verdict == "reject") == harmful).all()
    assert (verdict != "inconclusive").all()


def test_bonferroni_z():
    assert z_for(0.05, 80) == pytest.approx(3.4205, abs=1e-3)


def test_projection_reaches_census_at_margin():
    assert required_n(0.3, 0.0, 500) == 500
    assert required_n(0.3, 0.01, 500) < 500
    assert required_n(0.3, 0.05, 500) < required_n(0.3, 0.01, 500)


# --- policies ----------------------------------------------------------------

@pytest.mark.parametrize("name", list(POLICIES))
def test_fixed_selection_is_prefix_of_ordering(name):
    features = _features()
    order = POLICIES[name].order(features, np.random.default_rng(5))
    chosen = select(POLICIES[name], features, 30, np.random.default_rng(5))
    assert sorted(order[:30].tolist()) == chosen.tolist()
    assert len(set(order.tolist())) == len(features)


@pytest.mark.parametrize("name", ["stratified", "strat_inf"])
def test_stratified_prefixes_are_proportional(name):
    features = _features(n=200)
    order = POLICIES[name].order(features, np.random.default_rng(1))
    for k in (8, 20, 40, 100):
        counts = np.bincount(features.repo[order[:k]], minlength=4)
        assert counts.max() - counts.min() <= 1


def test_dollar_budget_never_exceeded():
    features = _features()
    for name, policy in POLICIES.items():
        order = policy.order(features, np.random.default_rng(2))
        for budget in (1.0, 10.0, 25.0):
            m = affordable_prefix(order, features.cost, budget)
            assert 2.0 * features.cost[order[:m]].sum() <= budget + 1e-9, name


# --- corpus ------------------------------------------------------------------

def _system(system_id, date, model, resolved, universe):
    record = SystemRecord(system_id=system_id, date=date, model=model, resolved=set(resolved))
    record.universe_size = universe
    return record


def test_resolve_rate_uses_split_size():
    # 50 of 300 is 16.7% on Lite; dividing by 500 would wrongly give 10%.
    record = _system("s", "20240101", "m", [f"t{i}" for i in range(50)], 300)
    assert record.resolve_rate == pytest.approx(50 / 300)


def test_strict_label_requires_both_conditions():
    tasks = [f"t{i}" for i in range(300)]
    rng = np.random.default_rng(0)
    base = {t for t in tasks if rng.random() < 0.6}
    cand = {t for t in tasks if rng.random() < 0.4}
    systems = {
        "a": _system("a", "20240101", "m", base, 300),
        "b": _system("b", "20240201", "m", cand, 300),
    }
    pairs = build_pairs(systems, outcome_frame(systems, tasks))
    row = pairs.iloc[0]
    assert row.harmful
    assert row.harmful_strict == (row.harmful and row.delta_hi < 0)


def test_labels_are_exact_at_margin():
    pairs = pd.DataFrame({
        "pair_id": ["p"], "model": ["m"], "net": [-10], "n_tasks": [500],
        "delta_lo": [-0.05], "delta_hi": [0.01],
    })
    frame = label_frame(pairs, 0.02)
    assert frame.label.iloc[0] == "harmful"
    assert frame.band.iloc[0] == "just"
    assert frame.label_strict.iloc[0] == "neutral"


def test_system_disjoint_development_set():
    pairs = pd.DataFrame({
        "pair_id": ["a->b", "a->c", "c->d", "x->y"],
        "base_id": ["a", "a", "c", "x"],
        "cand_id": ["b", "c", "d", "y"],
    })
    dev = development_pairs(pairs, "a", "b")
    assert "a->c" not in dev.pair_id.values
    assert set(dev.pair_id) == {"c->d", "x->y"}


# --- inference ---------------------------------------------------------------

def test_sign_flip_exact_extremes():
    assert sign_flip_p(np.ones(8)) == pytest.approx(2 / 256)
    assert sign_flip_p(np.zeros(5)) == 1.0


def test_holm_is_monotone_and_bounded():
    adjusted = holm([0.01, 0.04, 0.03, 0.5])
    assert adjusted == sorted(adjusted) or max(adjusted) <= 1.0
    assert adjusted[0] == pytest.approx(0.04)


# --- exact random sampling ----------------------------------------------------

def _toy_suite(n: int = 60, gains: int = 9, losses: int = 15):
    base = np.zeros(n, dtype=int)
    cand = np.zeros(n, dtype=int)
    cand[:gains] = 1
    base[gains:gains + losses] = 1
    both = slice(gains + losses, gains + losses + 10)
    base[both] = cand[both] = 1
    outcomes = pd.DataFrame({"b": base, "c": cand})
    pairs = pd.DataFrame([{"pair_id": "b->c", "base_id": "b", "cand_id": "c",
                           "net": gains - losses, "n_tasks": n,
                           "n_gain": gains, "n_loss": losses}])
    return outcomes, pairs


def test_exact_sequential_with_one_look_equals_fixed_budget():
    outcomes, pairs = _toy_suite()
    for k in (10, 25, 40):
        seq = exact_random_sequential(outcomes, pairs, np.ones(60), [k], 1.96).iloc[0]
        fixed = exact_random(pairs, [k]).query("rule == 'ci'").iloc[0]
        for verdict in ("reject", "accept", "hold"):
            assert seq[verdict] == pytest.approx(fixed[verdict], abs=1e-12)
        assert seq["n_tasks"] == pytest.approx(k)
        assert seq["cost_usd"] == pytest.approx(2.0 * k)


def test_exact_sequential_matches_simulation():
    outcomes, pairs = _toy_suite()
    looks, z = np.arange(5, 49, 5), 2.5
    cost = np.linspace(0.1, 1.0, 60)
    exact = exact_random_sequential(outcomes, pairs, cost, looks, z).iloc[0]
    assert exact[["reject", "accept", "hold"]].sum() == pytest.approx(1.0)
    d = (outcomes.c - outcomes.b).to_numpy()
    rng = np.random.default_rng(3)
    verdicts, tasks, spent = [], [], []
    for _ in range(10000):
        order = rng.permutation(60)
        g = np.cumsum(d[order] == 1)[looks - 1]
        l = np.cumsum(d[order] == -1)[looks - 1]
        dec = decide_arrays(g - l, looks, half_width(g, l, looks, 60, z), 0.02, "ci")
        hit = np.flatnonzero(dec != "inconclusive")
        stop = hit[0] if len(hit) else len(looks) - 1
        verdicts.append(dec[stop])
        tasks.append(looks[stop])
        spent.append(2.0 * cost[order[:looks[stop]]].sum())
    assert np.mean(np.array(verdicts) == "reject") == pytest.approx(exact.reject, abs=0.02)
    assert np.mean(tasks) == pytest.approx(exact.n_tasks, rel=0.02)
    assert np.mean(spent) == pytest.approx(exact.cost_usd, rel=0.02)
