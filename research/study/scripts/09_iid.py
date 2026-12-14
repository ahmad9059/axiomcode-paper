"""Model-based iid scenarios using archived frequencies, not fresh runs."""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from harness_audit.analysis import label_frame
from harness_audit.iid import iid_critical_values, iid_verdict

DATA = ROOT.parent / "data"
RES = DATA / "results"


def main():
    bounds = iid_critical_values(range(50, 401, 50))
    pairs = pd.read_csv(DATA / "corpus/pairs.csv")
    rows = [dict(pair_id=r.pair_id, **iid_verdict(r.n_gain/500, r.n_loss/500, bounds))
            for r in pairs.itertuples()]
    output = pd.DataFrame(rows).merge(label_frame(pairs), on="pair_id")
    output.to_csv(RES / "iid_pairs.csv", index=False)
    summary = {"bounds": bounds}
    for label in ["harmful", "useful", "neutral", "all"]:
        part = output if label == "all" else output[output.label == label]
        summary[label] = part[["accept", "reject", "hold", "tasks"]].mean().to_dict()
    (RES / "iid.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
