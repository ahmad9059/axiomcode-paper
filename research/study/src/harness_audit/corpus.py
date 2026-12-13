"""Build a replay corpus of historical same-model comparisons from the
SWE-bench archive.

The SWE-bench ``experiments`` repository archives every leaderboard submission:
a system identifier, metadata (model, scaffold), and the set of instances the
system resolved on a fixed split. Two archived systems that share a model form a
historical comparison: the model identifier is held constant and the scaffold,
prompts, tools, and context policy differ.

Two facts about the archive drive the loader:

1. ``results.json`` lists only *resolved* and *no-generation* instances. The
   loader treats every instance of the split as evaluated, with
   ``resolved = False`` unless listed. This matches how leaderboard submissions
   are produced but cannot be verified from the archive alone.
2. A minority of submissions ship ``per_instance_details.json``, which gives an
   explicit boolean per instance and the recorded dollar cost of each run. Those
   files are the only source of per-task cost.

Ground-truth labels are computed from integer counts so that a decline of
exactly the margin is classified identically everywhere.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
import yaml

from .decision import as_fraction, is_harmful, is_useful

DEFAULT_SPLIT = "verified"
DEFAULT_MARGIN = 0.02

# A submission resolving fewer than this fraction of its split is treated as
# non-functional (broken parser, truncated run) and excluded from pairing.
MIN_RESOLVE_RATE = 0.15
MAX_RESOLVE_RATE = 0.95
MIN_RESOLVED = 25


@dataclass
class SystemRecord:
    """One archived submission."""

    system_id: str
    date: str
    display: str = ""
    model: str = ""
    agent: str = ""
    source: str = "results"  # "results" or "per_instance"
    checked: bool = False
    universe_size: int = 0
    resolved: set[str] = field(default_factory=set)
    no_generation: set[str] = field(default_factory=set)
    costs: dict[str, float] = field(default_factory=dict)
    api_calls: dict[str, int] = field(default_factory=dict)

    @property
    def resolve_rate(self) -> float:
        if not self.universe_size:
            raise ValueError("universe_size must be set before using resolve_rate")
        return len(self.resolved) / self.universe_size


def _read_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return yaml.safe_load(path.read_text()) or {}
    except Exception:  # malformed metadata should not abort a corpus build
        return {}


def _model_string(tags: dict) -> str:
    models = tags.get("model") or []
    if isinstance(models, str):
        models = [models]
    models = [str(m).strip() for m in models if str(m).strip()]
    return "|".join(models)


def load_system(directory: Path) -> tuple[SystemRecord | None, str]:
    """Parse one archived submission directory.

    Returns the record (or ``None``) and a short reason code for the selection
    flow: ``ok``, ``no_results``, or ``too_few_resolved``.
    """
    system_id = directory.name
    meta = _read_yaml(directory / "metadata.yaml")
    tags = meta.get("tags") or {}
    info = meta.get("info") or {}

    record = SystemRecord(
        system_id=system_id,
        date=system_id.split("_", 1)[0],
        display=str(info.get("name") or system_id),
        model=_model_string(tags),
        agent=str(tags.get("agent") or ""),
        checked=bool(tags.get("checked")),
    )

    pid = directory / "per_instance_details.json"
    results = directory / "results" / "results.json"
    if pid.exists():
        payload = json.loads(pid.read_text())
        record.source = "per_instance"
        for instance, detail in payload.items():
            if not isinstance(detail, dict):
                continue
            if detail.get("resolved"):
                record.resolved.add(instance)
            if detail.get("cost") is not None:
                record.costs[instance] = float(detail["cost"])
            if detail.get("api_calls") is not None:
                record.api_calls[instance] = int(detail["api_calls"])
    elif results.exists():
        payload = json.loads(results.read_text())
        if "resolved" not in payload:
            return None, "no_results"
        record.source = "results"
        record.resolved = set(payload.get("resolved") or [])
        record.no_generation = set(payload.get("no_generation") or [])
    else:
        return None, "no_results"

    if len(record.resolved) < MIN_RESOLVED:
        return None, "too_few_resolved"
    return record, "ok"


def load_archive(
    root: Path, split: str = DEFAULT_SPLIT
) -> tuple[dict[str, SystemRecord], dict[str, int]]:
    base = Path(root) / "evaluation" / split
    if not base.exists():
        raise FileNotFoundError(
            f"{base} not found: clone https://github.com/SWE-bench/experiments "
            f"into {root} and check out the commit recorded in provenance.json"
        )
    systems: dict[str, SystemRecord] = {}
    counts = {"directories": 0, "no_results": 0, "too_few_resolved": 0}
    for directory in sorted(p for p in base.iterdir() if p.is_dir()):
        counts["directories"] += 1
        record, reason = load_system(directory)
        if record is None:
            counts[reason] += 1
            continue
        systems[record.system_id] = record
    counts["loaded"] = len(systems)
    return systems, counts


def load_universe(path: Path | None) -> pd.DataFrame:
    """Official task metadata for the split. Required.

    Using the official instance list rather than the union of resolved instances
    matters: instances nobody resolved would otherwise disappear from the corpus,
    removing exactly the hardest tasks.
    """
    if path is None or not Path(path).exists():
        raise FileNotFoundError(
            f"official task metadata not found at {path}; download the split's "
            "test parquet (see README) instead of falling back to resolved instances"
        )
    frame = pd.read_parquet(path)
    keep = frame[["instance_id", "repo"]].copy()
    keep["official_difficulty"] = frame["difficulty"] if "difficulty" in frame.columns else np.nan
    for column in ("FAIL_TO_PASS", "PASS_TO_PASS"):
        if column in frame.columns:
            keep[f"n_{column.lower()}"] = frame[column].apply(_count_items)
    return keep


def _count_items(value) -> int:
    if isinstance(value, str):
        try:
            return len(json.loads(value))
        except json.JSONDecodeError:
            return len([v for v in value.split(",") if v.strip()])
    if value is None:
        return 0
    return len(value)


def outcome_frame(
    systems: dict[str, SystemRecord], universe: Iterable[str]
) -> pd.DataFrame:
    """Wide 0/1 matrix: rows are instances, columns are systems."""
    universe = list(universe)
    columns = {}
    for system_id, system in systems.items():
        columns[system_id] = np.fromiter(
            (1 if i in system.resolved else 0 for i in universe),
            dtype=np.int8,
            count=len(universe),
        )
    return pd.DataFrame(columns, index=pd.Index(universe, name="instance_id"))


def task_table(
    systems: dict[str, SystemRecord],
    universe: pd.DataFrame,
    outcomes: pd.DataFrame,
) -> pd.DataFrame:
    """Per-task cost and difficulty.

    ``cost_median_usd`` is the median recorded cost of one agent run on the task
    across cost reporters outside the comparison pool. ``difficulty`` is the mean
    resolve rate over all loaded systems.
    """
    costs: dict[str, list[float]] = {}
    for system in systems.values():
        for instance, cost in system.costs.items():
            costs.setdefault(instance, []).append(cost)
    tasks = universe.copy()
    tasks["cost_median_usd"] = [
        float(np.median(costs[i])) if i in costs else np.nan for i in tasks.instance_id
    ]
    tasks["n_cost_obs"] = [len(costs.get(i, [])) for i in tasks.instance_id]
    tasks["difficulty"] = outcomes.reindex(tasks.instance_id).mean(axis=1).to_numpy()
    return tasks


def eligible_systems(systems: dict[str, SystemRecord]) -> list[SystemRecord]:
    return [
        s for s in systems.values()
        if MIN_RESOLVE_RATE <= s.resolve_rate <= MAX_RESOLVE_RATE
    ]


def build_pairs(
    systems: dict[str, SystemRecord],
    outcomes: pd.DataFrame,
    margin: float = DEFAULT_MARGIN,
) -> pd.DataFrame:
    """All same-model pairs, ordered by submission date (base before candidate)."""
    by_model: dict[str, list[SystemRecord]] = {}
    for system in eligible_systems(systems):
        if not system.model:
            continue
        by_model.setdefault(system.model, []).append(system)

    n_tasks = len(outcomes.index)
    rows = []
    for model, members in by_model.items():
        members = sorted(members, key=lambda s: (s.date, s.system_id))
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                base, cand = members[i], members[j]
                yb = outcomes[base.system_id].to_numpy()
                yc = outcomes[cand.system_id].to_numpy()
                gain = int(((yc == 1) & (yb == 0)).sum())
                loss = int(((yc == 0) & (yb == 1)).sum())
                both = int(((yc == 1) & (yb == 1)).sum())
                net = gain - loss
                rows.append(
                    {
                        "pair_id": f"{base.system_id}->{cand.system_id}",
                        "base_id": base.system_id,
                        "cand_id": cand.system_id,
                        "model": model,
                        "base_agent": base.agent,
                        "cand_agent": cand.agent,
                        "n_tasks": n_tasks,
                        "base_rate": float(yb.mean()),
                        "cand_rate": float(yc.mean()),
                        "n_gain": gain,
                        "n_loss": loss,
                        "n_both": both,
                        "n_neither": n_tasks - gain - loss - both,
                        "net": net,
                        "delta_true": net / n_tasks,
                    }
                )
    pairs = pd.DataFrame(rows)
    if pairs.empty:
        return pairs

    # Paired bootstrap interval for the full-suite effect, used only for the
    # stricter robustness population.
    rng = np.random.default_rng(20261210)
    los, his = [], []
    for row in pairs.itertuples():
        diff = outcomes[row.cand_id].to_numpy() - outcomes[row.base_id].to_numpy()
        idx = rng.integers(0, len(diff), size=(2000, len(diff)))
        boot = diff[idx].mean(axis=1)
        los.append(float(np.percentile(boot, 2.5)))
        his.append(float(np.percentile(boot, 97.5)))
    pairs["delta_lo"] = los
    pairs["delta_hi"] = his

    pairs["harmful"] = [is_harmful(r.net, r.n_tasks, margin) for r in pairs.itertuples()]
    pairs["useful"] = [is_useful(r.net, r.n_tasks, margin) for r in pairs.itertuples()]
    pairs["harmful_strict"] = pairs["harmful"] & (pairs["delta_hi"] < 0)
    return pairs.reset_index(drop=True)


def repo_deltas(
    outcomes: pd.DataFrame, pair: pd.Series, tasks: pd.DataFrame
) -> pd.DataFrame:
    """Per-repository effect of one comparison (used for the masking analysis)."""
    diff = outcomes[pair.cand_id] - outcomes[pair.base_id]
    frame = pd.DataFrame(
        {
            "repo": tasks.set_index("instance_id").loc[diff.index, "repo"],
            "diff": diff.values,
        }
    )
    grouped = frame.groupby("repo")["diff"].agg(["mean", "count"])
    return grouped.rename(columns={"mean": "delta", "count": "n"})


def _apply_cost_source(tasks: pd.DataFrame, cost_source: Path | None) -> pd.DataFrame:
    """Borrow per-task costs from another corpus when this split has none."""
    if cost_source is None or not Path(cost_source).exists():
        return tasks
    reference = pd.read_csv(cost_source)[["instance_id", "cost_median_usd"]]
    reference = reference.rename(columns={"cost_median_usd": "cost_reference"})
    merged = tasks.merge(reference, on="instance_id", how="left")
    merged["cost_median_usd"] = merged["cost_median_usd"].fillna(merged["cost_reference"])
    return merged.drop(columns=["cost_reference"])


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git_commit(root: Path) -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
        ).strip()
    except Exception:
        return "unknown"


def selection_flow(
    systems: dict[str, SystemRecord], load_counts: dict[str, int], pairs: pd.DataFrame
) -> dict[str, int]:
    eligible = eligible_systems(systems)
    named = [s for s in eligible if s.model]
    groups: dict[str, int] = {}
    for s in named:
        groups[s.model] = groups.get(s.model, 0) + 1
    repeated = {m: c for m, c in groups.items() if c >= 2}
    return {
        "directories": load_counts["directories"],
        "no_results": load_counts["no_results"],
        "too_few_resolved": load_counts["too_few_resolved"],
        "loaded": load_counts["loaded"],
        "outside_resolve_window": load_counts["loaded"] - len(eligible),
        "eligible": len(eligible),
        "missing_model": len(eligible) - len(named),
        "named": len(named),
        "model_strings": len(groups),
        "singletons": sum(1 for c in groups.values() if c == 1),
        "repeated_groups": len(repeated),
        "systems_in_repeated_groups": sum(repeated.values()),
        "pairs": int(len(pairs)),
        "largest_group": max(repeated.values()) if repeated else 0,
    }


def build_corpus(
    archive_root: Path,
    out_dir: Path,
    split: str = DEFAULT_SPLIT,
    universe_path: Path | None = None,
    cost_source: Path | None = None,
    margin: float = DEFAULT_MARGIN,
) -> dict[str, Path]:
    """Materialise the corpus and return the paths that were written."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    systems, load_counts = load_archive(archive_root, split)
    official = load_universe(universe_path)
    universe = sorted(official.instance_id.tolist())
    if len(set(universe)) != len(universe) or official.instance_id.isna().any():
        raise ValueError("invalid official task IDs")
    task_ids = set(universe)
    for system in systems.values():
        if not system.resolved <= task_ids:
            raise ValueError(f"resolved IDs outside {split}: {system.system_id}")
        if system.costs and (set(system.costs) != task_ids or
                             any(not np.isfinite(c) or c < 0 for c in system.costs.values())):
            raise ValueError(f"incomplete or invalid price vector: {system.system_id}")
        system.universe_size = len(universe)

    outcomes = outcome_frame(systems, universe)
    pairs = build_pairs(systems, outcomes, margin)
    targets = set(pairs.base_id) | set(pairs.cand_id)
    donors = {key: s for key, s in systems.items() if s.costs and key not in targets}
    tasks = task_table(donors, official, outcomes)
    tasks = _apply_cost_source(tasks, cost_source)
    if tasks["cost_median_usd"].notna().any():
        tasks["cost_imputed"] = tasks["cost_median_usd"].isna()
        tasks["cost_median_usd"] = tasks["cost_median_usd"].fillna(
            tasks["cost_median_usd"].median()
        )
    else:
        raise ValueError("no per-task cost available; pass cost_source")

    system_rows = [
        {
            "system_id": s.system_id,
            "date": s.date,
            "display": s.display,
            "model": s.model,
            "agent": s.agent,
            "source": s.source,
            "checked": s.checked,
            "resolve_rate": s.resolve_rate,
            "reported_cost": bool(s.costs),
        }
        for s in systems.values()
    ]

    paths = {
        "systems": out_dir / "systems.csv",
        "tasks": out_dir / "tasks.csv",
        "outcomes": out_dir / "outcomes.parquet",
        "pairs": out_dir / "pairs.csv",
        "provenance": out_dir / "provenance.json",
    }
    pd.DataFrame(system_rows).to_csv(paths["systems"], index=False)
    tasks.to_csv(paths["tasks"], index=False)
    outcomes.to_parquet(paths["outcomes"])
    pairs.to_csv(paths["pairs"], index=False)

    provenance = {
        "split": split,
        "archive_commit": _git_commit(archive_root),
        "price_donors": sorted(donors),
        "universe_file": Path(universe_path).name,
        "universe_sha256": _sha256(Path(universe_path)),
        "n_instances": len(universe),
        "margin": str(as_fraction(margin)),
        "min_resolve_rate": MIN_RESOLVE_RATE,
        "max_resolve_rate": MAX_RESOLVE_RATE,
        "min_resolved": MIN_RESOLVED,
        "selection_flow": selection_flow(systems, load_counts, pairs),
    }
    paths["provenance"].write_text(json.dumps(provenance, indent=2))
    return paths
