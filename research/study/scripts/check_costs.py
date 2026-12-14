"""Offline cross-check of the Verified price pool and reported audit costs."""
import csv
import json
from math import isclose
from pathlib import Path
from statistics import mean


DATA = Path(__file__).resolve().parents[2] / "data"


def rows(name):
    with (DATA / name).open(newline="") as handle:
        return list(csv.DictReader(handle))


def main():
    if not __debug__:
        raise RuntimeError("cost checks require assertions enabled")
    reporters = {r["system_id"] for r in rows("corpus/systems.csv")
                 if r["reported_cost"] == "True"}
    pairs = rows("corpus/pairs.csv")
    targets = {p[key] for p in pairs for key in ("base_id", "cand_id")}
    donors = reporters - targets
    provenance = json.loads((DATA / "corpus/provenance.json").read_text())
    assert donors == set(provenance["price_donors"])
    print(f"{len(reporters)} reporters, {len(donors)} donors. Excluded:")
    print(*sorted(reporters & targets), sep="\n")
    tasks = rows("corpus/tasks.csv")
    assert all(int(t["n_cost_obs"]) == len(donors) for t in tasks)
    full = 2 * sum(float(t["cost_median_usd"]) for t in tasks)
    gate = json.loads((DATA / "results/gate.json").read_text())
    fixed = gate["fixed"]
    cost = full * fixed["tasks"] / len(tasks)
    assert isclose(cost, fixed["cost"])
    print(f"Full: ${full:.2f}; fixed {fixed['tasks']}: ${cost:.2f}")

    nets = {p["pair_id"]: int(p["net"]) for p in pairs}
    costs = {"neutral": [], "harmful": [], "useful": []}
    seen = set()
    for row in rows("results/exact_sequential.csv"):
        if row["threshold"] != "boundary":
            continue
        key = row["pair_id"]
        assert key not in seen
        seen.add(key)
        net = nets[key] * 50
        label = "harmful" if net <= -len(tasks) else "useful" if net >= len(tasks) else "neutral"
        costs[label].append(float(row["completion_cost"]))
    assert seen == set(nets)
    for label, values in costs.items():
        assert isclose(mean(values), gate["primary"][label]["completed_cost"])
        print(f"With completion, {label} (n={len(values)}): ${mean(values):.2f}")


if __name__ == "__main__":
    main()
