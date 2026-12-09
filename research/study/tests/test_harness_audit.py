"""Unit tests for the corpus, policy, gate and aggregation code.

Run with ``python -m pytest tests`` from ``research/study``.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from harness_audit.analysis import label_updates
from harness_audit.corpus import build_pairs, outcome_frame, task_table
from harness_audit.decision import Decision, decide, estimate, paired_interval
from harness_audit.policies import POLICIES, compute_features


class _System:
    def __init__(self, system_id, date, model, resolved, rate=None):
        self.system_id = system_id
        self.date = date
        self.model = model
        self.agent = "test"
        self.resolved = set(resolved)
        self.costs = {}
        self.no_generation = set()
        self.source = "results"
        self.checked = True

    @property
    def resolve_rate(self):
        return len(self.resolved) / 500


def _fake_corpus(n_tasks=500):
    rng = np.random.default_rng(0)
    tasks = [f"repo{i % 3}/x-{i}" for i in range(n_tasks)]
    base = {t for t in tasks if rng.random() < 0.4}
    cand = {t for t in tasks if rng.random() < 0.6}
    systems = {
        "a": _System("a", "20240101", "m", base),
        "b": _System("b", "20240201", "m", cand),
    }
    tasks_frame = pd.DataFrame(
        {
            "instance_id": tasks,
            "repo": [t.split("/")[0] for t in tasks],
            "cost_median_usd": 0.25,
            "difficulty": 0.5,
        }
    )
    return systems, tasks_frame, tasks


def test_paired_interval_does_not_collapse_on_zero_sample():
    delta, lo, hi = paired_interval(0, 0, 5)
    assert delta == 0.0
    assert hi - lo > 0.2, "all-zero sample must not produce a zero-width interval"


def test_paired_interval_narrows_with_n():
    widths = [paired_interval(0, 0, n)[2] - paired_interval(0, 0, n)[1] for n in (10, 100, 1000)]
    assert widths[0] > widths[1] > widths[2]


def test_decision_rules():
    decisive_harm = estimate(np.full(100, -1))
    assert decide(decisive_harm, 0.02, "ci") is Decision.REJECT

    decisive_good = estimate(np.full(100, 1))
    assert decide(decisive_good, 0.02, "ci") is Decision.ACCEPT

    ambiguous = estimate(np.zeros(20))
    assert decide(ambiguous, 0.02, "ci") is Decision.INCONCLUSIVE
    assert decide(ambiguous, 0.02, "point") is Decision.ACCEPT


def test_policies_return_k_unique_indices():
    _, tasks_frame, tasks = _fake_corpus(200)
    outcomes = pd.DataFrame(
        np.random.default_rng(1).integers(0, 2, size=(200, 4)),
        index=tasks,
        columns=["s0", "s1", "s2", "s3"],
    )
    pairs = pd.DataFrame(
        {
            "pair_id": ["s0->s1", "s2->s3"],
            "base_id": ["s0", "s2"],
            "cand_id": ["s1", "s3"],
            "delta_true": [0.1, -0.1],
            "delta_lo": [0.05, -0.15],
            "delta_hi": [0.15, -0.05],
            "n_gain": [30, 20],
            "n_loss": [10, 30],
            "n_tasks": [200, 200],
        }
    )
    features = compute_features(outcomes, pairs, tasks_frame)
    for name, policy in POLICIES.items():
        chosen = policy.select(features, 25, np.random.default_rng(2))
        assert len(chosen) == 25, name
        assert len(set(chosen.tolist())) == 25, f"{name} returned duplicates"


def test_features_do_not_depend_on_test_pairs():
    _, tasks_frame, tasks = _fake_corpus(100)
    outcomes = pd.DataFrame(
        np.random.default_rng(3).integers(0, 2, size=(100, 4)),
        index=tasks,
        columns=["s0", "s1", "s2", "s3"],
    )
    dev = pd.DataFrame({"pair_id": ["s0->s1"], "base_id": ["s0"], "cand_id": ["s1"]})
    features_a = compute_features(outcomes, dev, tasks_frame)
    features_b = compute_features(outcomes, dev.iloc[:0], tasks_frame)
    assert not np.allclose(features_a.sensitivity, features_b.sensitivity)


def test_pairs_are_chronological_and_same_model():
    systems, tasks_frame, tasks = _fake_corpus(500)
    outcomes = outcome_frame(systems, tasks)
    pairs = build_pairs(systems, outcomes, min_tasks=100)
    assert len(pairs) == 1
    row = pairs.iloc[0]
    assert row.base_id == "a" and row.cand_id == "b"
    assert row.delta_true > 0


def test_label_updates_separates_neutral():
    pairs = pd.DataFrame(
        {
            "delta_true": [0.05, -0.05, 0.001],
            "delta_lo": [0.04, -0.06, -0.01],
            "delta_hi": [0.06, -0.04, 0.01],
        }
    )
    labels = label_updates(pairs, 0.02).label.tolist()
    assert labels == ["useful", "harmful", "neutral"]


def test_label_is_effect_based_not_significance_based():
    # A three-point decline whose interval touches zero is still harmful:
    # requiring significance would discard exactly the small cases an audit
    # is most likely to miss.
    pairs = pd.DataFrame(
        {"delta_true": [-0.03], "delta_lo": [-0.07], "delta_hi": [0.001]}
    )
    assert label_updates(pairs, 0.02).label.iloc[0] == "harmful"
    assert label_updates(pairs, 0.02).label_strict.iloc[0] == "neutral"


def test_power_approaches_census_as_effect_shrinks():
    from harness_audit.decision import required_n

    small = required_n(0.3, 0.005, population_size=500)
    large = required_n(0.3, 0.05, population_size=500)
    assert small <= 500 < large + 500
    assert small > large
    # Without the correction the requirement grows without bound.
    uncorrected = required_n(0.3, 0.005, population_size=None)
    assert uncorrected > 500


def test_system_disjoint_development_set():
    from harness_audit.runner import development_pairs

    pairs = pd.DataFrame(
        {
            "pair_id": ["a->b", "a->c", "c->d", "x->y"],
            "base_id": ["a", "a", "c", "x"],
            "cand_id": ["b", "c", "d", "y"],
        }
    )
    dev = development_pairs(pairs, "a", "b")
    assert "a->b" not in dev.pair_id.values
    assert "a->c" not in dev.pair_id.values  # shares system a
    assert "c->d" in dev.pair_id.values
    assert "x->y" in dev.pair_id.values
