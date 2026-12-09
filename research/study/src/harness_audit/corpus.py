"""Build a replay corpus of real harness updates from the SWE-bench archive.

The SWE-bench ``experiments`` repository archives every leaderboard submission:
a system identifier, metadata (model, scaffold), and the set of instances the
system resolved on a fixed split.  Because the split is fixed, two archived
systems that share a model form a *real* harness update: the model is held
constant and the surrounding scaffold, prompts, tools, and context policy
differ.

Two facts about the archive drive the loader:

1. ``results.json`` lists only *resolved* and *no-generation* instances.  The
   remaining instances were evaluated and failed.  Leaderboard submissions are
   required to run the full split, so the loader treats every instance of the
   split as evaluated, with ``resolved = False`` unless listed.
2. A minority of submissions ship ``per_instance_details.json``, which gives an
   explicit boolean per instance *and* the recorded dollar cost of that run.
   Those files are the only source of real per-task cost, so they are used to
   build a per-task cost model that the rest of the analysis reuses.

The loader never looks at a candidate's *predicted* patch, only at outcomes,
so it cannot leak information to a selection policy.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
import yaml

# Split used throughout the paper.  Verified is the only split with enough
# archived systems to form same-model pairs.
DEFAULT_SPLIT = "verified"
DEFAULT_UNIVERSE_SIZE = 500

# A submission that resolves fewer than this fraction of the suite is treated
# as non-functional (broken parser, truncated run, harness incompatibility) and
# excluded, because it does not represent a harness a maintainer could ship.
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
    resolved: set[str] = field(default_factory=set)
    no_generation: set[str] = field(default_factory=set)
    costs: dict[str, float] = field(default_factory=dict)
    api_calls: dict[str, int] = field(default_factory=dict)

    @property
    def resolve_rate(self) -> float:
        return len(self.resolved) / DEFAULT_UNIVERSE_SIZE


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


def load_system(directory: Path) -> SystemRecord | None:
    """Parse one archived submission directory, or return ``None``."""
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
            return None
        record.source = "results"
        record.resolved = set(payload.get("resolved") or [])
        record.no_generation = set(payload.get("no_generation") or [])
    else:
        return None

    if len(record.resolved) < MIN_RESOLVED:
        return None
    return record


def load_archive(root: Path, split: str = DEFAULT_SPLIT) -> dict[str, SystemRecord]:
    base = Path(root) / "evaluation" / split
    if not base.exists():
        raise FileNotFoundError(
            f"{base} not found: clone https://github.com/SWE-bench/experiments "
            f"into {root}"
        )
    systems: dict[str, SystemRecord] = {}
    for directory in sorted(p for p in base.iterdir() if p.is_dir()):
        record = load_system(directory)
        if record is not None:
            systems[record.system_id] = record
    return systems


def load_universe(path: Path | None) -> pd.DataFrame:
    """Official task metadata for the split (500 rows for Verified).

    Using the official instance list rather than the union of resolved
    instances matters: instances nobody ever resolved would otherwise silently
    disappear from the corpus, removing exactly the hardest tasks.
    """
    if path is None or not Path(path).exists():
        return pd.DataFrame(columns=["instance_id", "repo", "official_difficulty"])
    frame = pd.read_parquet(path)
    keep = frame[["instance_id", "repo"]].copy()
    if "difficulty" in frame.columns:
        keep["official_difficulty"] = frame["difficulty"]
    else:
        keep["official_difficulty"] = np.nan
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


def task_table(
    systems: dict[str, SystemRecord], universe: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Per-task difficulty and real cost, aggregated over cost-reporting runs.

    ``cost_median_usd`` is the median dollar cost of a single agent run on the
    task across every archived run that reported cost.  It is a property of the
    task (repository size, test surface, number of turns needed), which is what
    a budget-aware policy needs; it is *not* a property of any one harness.
    """
    costs: dict[str, list[float]] = {}
    resolutions: dict[str, list[int]] = {}
    for system in systems.values():
        for instance in system.resolved:
            resolutions.setdefault(instance, []).append(1)
        for instance, cost in system.costs.items():
            costs.setdefault(instance, []).append(cost)
            resolutions.setdefault(instance, []).append(0 if instance not in system.resolved else 1)

    rows = []
    for instance in sorted(resolutions):
        c = np.asarray(costs.get(instance, []), dtype=float)
        r = np.asarray(resolutions[instance], dtype=float)
        rows.append(
            {
                "instance_id": instance,
                "cost_median_usd": float(np.median(c)) if c.size else np.nan,
                "cost_mean_usd": float(c.mean()) if c.size else np.nan,
                "n_cost_obs": int(c.size),
                "difficulty": float(r.mean()),  # mean resolve rate over systems
                "n_obs": int(r.size),
            }
        )
    tasks = pd.DataFrame(rows)
    if universe is not None and len(universe):
        tasks = universe.merge(tasks, on="instance_id", how="left")
    if "repo" in tasks.columns:
        tasks["repo"] = tasks["repo"].fillna(
            tasks.instance_id.str.split("__").str[0]
        )
    else:
        tasks["repo"] = tasks.instance_id.str.split("__").str[0]
    # Tasks no archived run ever resolved still exist in the suite.
    tasks["difficulty"] = tasks["difficulty"].fillna(0.0)
    tasks["n_obs"] = tasks["n_obs"].fillna(0).astype(int)
    # Fill gaps for tasks that no cost-reporting run touched with the median of
    # the observed distribution, so every task has a usable cost estimate.
    if tasks["cost_median_usd"].notna().any():
        tasks["cost_median_usd"] = tasks["cost_median_usd"].fillna(
            tasks["cost_median_usd"].median()
        )
    return tasks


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


def _chronological(a: SystemRecord, b: SystemRecord) -> tuple[SystemRecord, SystemRecord]:
    """Return (base, candidate) so the candidate is the later submission."""
    if a.date < b.date:
        return a, b
    if b.date < a.date:
        return b, a
    return (a, b) if a.system_id < b.system_id else (b, a)


def build_pairs(
    systems: dict[str, SystemRecord],
    outcomes: pd.DataFrame,
    min_tasks: int = 300,
) -> pd.DataFrame:
    """All same-model chronological pairs with a usable outcome overlap."""
    by_model: dict[str, list[SystemRecord]] = {}
    for system in systems.values():
        if not system.model:
            continue
        if not (MIN_RESOLVE_RATE <= system.resolve_rate <= MAX_RESOLVE_RATE):
            continue
        by_model.setdefault(system.model, []).append(system)

    rows = []
    for model, members in by_model.items():
        members = sorted(members, key=lambda s: (s.date, s.system_id))
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                base, cand = members[i], members[j]
                if base.system_id == cand.system_id:
                    continue
                tasks = outcomes.index
                diff = outcomes[cand.system_id].to_numpy() - outcomes[base.system_id].to_numpy()
                if len(tasks) < min_tasks:
                    continue
                delta = float(diff.mean())
                rows.append(
                    {
                        "pair_id": f"{base.system_id}->{cand.system_id}",
                        "base_id": base.system_id,
                        "cand_id": cand.system_id,
                        "model": model,
                        "base_agent": base.agent,
                        "cand_agent": cand.agent,
                        "n_tasks": int(len(tasks)),
                        "base_rate": float(outcomes[base.system_id].mean()),
                        "cand_rate": float(outcomes[cand.system_id].mean()),
                        "delta_true": delta,
                        "n_gain": int((diff > 0).sum()),
                        "n_loss": int((diff < 0).sum()),
                    }
                )
    pairs = pd.DataFrame(rows)
    if pairs.empty:
        return pairs

    # Paired bootstrap CI for the true delta on the full suite.
    rng = np.random.default_rng(20261210)
    los, his = [], []
    for row in pairs.itertuples():
        diff = outcomes[row.cand_id].to_numpy() - outcomes[row.base_id].to_numpy()
        n = len(diff)
        idx = rng.integers(0, n, size=(2000, n))
        boot = diff[idx].mean(axis=1)
        los.append(float(np.percentile(boot, 2.5)))
        his.append(float(np.percentile(boot, 97.5)))
    pairs["delta_lo"] = los
    pairs["delta_hi"] = his
    # Operational labels are defined by the point effect, not by a second
    # significance filter. Requiring an interval to exclude zero would remove
    # small regressions, which are exactly the cases a cheap audit is most
    # likely to mishandle.
    pairs["harmful"] = pairs.delta_true <= -0.02
    pairs["useful"] = pairs.delta_true >= 0.02
    pairs["harmful_strict"] = (pairs.delta_hi < 0) & pairs.delta_true <= -0.02
    return pairs.reset_index(drop=True)


def repo_deltas(
    outcomes: pd.DataFrame, pair: pd.Series, tasks: pd.DataFrame
) -> pd.DataFrame:
    """Per-repository effect of one update (used for masking analysis)."""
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
    """Borrow per-task costs from another corpus when this split has none.

    Only the Verified split contains runs that reported dollar cost.  The Lite
    replication inherits those task-level costs by instance id, falling back to
    the Verified median for instances that are not shared.
    """
    if cost_source is None or not Path(cost_source).exists():
        return tasks
    reference = pd.read_csv(cost_source)[["instance_id", "cost_median_usd"]]
    reference = reference.rename(columns={"cost_median_usd": "cost_reference"})
    merged = tasks.merge(reference, on="instance_id", how="left")
    merged["cost_median_usd"] = merged["cost_median_usd"].fillna(merged["cost_reference"])
    if merged["cost_median_usd"].isna().all():
        return tasks
    merged["cost_median_usd"] = merged["cost_median_usd"].fillna(
        merged["cost_median_usd"].median()
    )
    return merged.drop(columns=["cost_reference"])


def build_corpus(
    archive_root: Path,
    out_dir: Path,
    split: str = DEFAULT_SPLIT,
    min_tasks: int = 300,
    universe_path: Path | None = None,
    cost_source: Path | None = None,
) -> dict[str, Path]:
    """Materialise the corpus and return the paths that were written."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    systems = load_archive(archive_root, split)
    official = load_universe(universe_path)
    if len(official):
        universe = sorted(official.instance_id.tolist())
    else:
        universe = sorted({i for s in systems.values() for i in s.resolved})
    tasks = task_table(systems, official if len(official) else None)
    tasks = _apply_cost_source(tasks, cost_source)
    if tasks["cost_median_usd"].isna().all():
        tasks["cost_median_usd"] = 0.25
    else:
        tasks["cost_median_usd"] = tasks["cost_median_usd"].fillna(
            tasks["cost_median_usd"].median()
        )
    outcomes = outcome_frame(systems, universe)
    pairs = build_pairs(systems, outcomes, min_tasks=min_tasks)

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

    eligible = [s for s in systems.values() if MIN_RESOLVE_RATE <= s.resolve_rate <= MAX_RESOLVE_RATE]
    by_model: dict[str, list[str]] = {}
    for s in eligible:
        if s.model:
            by_model.setdefault(s.model, []).append(s.system_id)
    pairable_groups = {m: ids for m, ids in by_model.items() if len(ids) >= 2}
    provenance = {
        "archive": str(archive_root),
        "selection_flow": {
            "archived_parsed": len(systems),
            "resolve_rate_eligible": len(eligible),
            "pairable_groups": len(pairable_groups),
            "pairable_systems": sum(len(v) for v in pairable_groups.values()),
            "pairs": len(pairs),
        },
        "split": split,
        "universe": str(universe_path) if universe_path else "union-of-resolved",
        "n_systems_loaded": len(systems),
        "n_instances": len(universe),
        "n_pairs": int(len(pairs)),
        "min_resolve_rate": MIN_RESOLVE_RATE,
        "max_resolve_rate": MAX_RESOLVE_RATE,
        "universe_size": DEFAULT_UNIVERSE_SIZE,
        "archive_commit": _git_commit(archive_root),
    }
    paths["provenance"].write_text(json.dumps(provenance, indent=2))
    return paths


def _git_commit(root: Path) -> str:
    import subprocess

    try:
        return subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
        ).strip()
    except Exception:
        return "unknown"
