#!/usr/bin/env python3
"""Generate the paper's data figures as pgfplots sources.

pgfplots (rather than matplotlib) keeps the figures in the same fonts as the
manuscript and keeps every plotted number traceable to a CSV in
``data/results``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

DATA = ROOT.parent / "data/results"
FIGDIR = ROOT.parent / "paper/figures"
CSVDIR = FIGDIR / "data"


def write(name: str, header: str, rows: list[str]) -> None:
    (CSVDIR / name).write_text(header + "\n" + "\n".join(rows) + "\n")


def main() -> int:
    CSVDIR.mkdir(parents=True, exist_ok=True)
    facts = json.loads((DATA / "facts.json").read_text())
    pairs = pd.read_csv(ROOT.parent / "data/corpus/pairs.csv")

    # --- 1. distribution of effect sizes -----------------------------------
    deltas = np.sort(pairs.delta_true.to_numpy()) * 100
    bins = np.arange(-22, 24, 2)
    counts, edges = np.histogram(deltas, bins=bins)
    write(
        "effect-sizes.csv",
        "lo,hi,count",
        [f"{edges[i]:.0f},{edges[i+1]:.0f},{counts[i]}" for i in range(len(counts))],
    )

    # --- 2. detection vs budget -------------------------------------------
    policies = ["random", "stratified", "cheapest", "informative", "delta_corr", "neyman"]
    budgets = [int(b) for b in facts["budgets"]]
    header = "budget," + ",".join(policies)
    rows = []
    for b in budgets:
        vals = [f"{facts['detect'][p][str(b)]*100:.1f}" for p in policies]
        rows.append(f"{b}," + ",".join(vals))
    write("detection.csv", header, rows)

    # --- 3. gate comparison ------------------------------------------------
    header = "budget,point,ci,point_fa,ci_fa"
    rows = []
    for b in budgets:
        rows.append(
            f"{b},{facts['detect_point']['delta_corr'][str(b)]*100:.1f},"
            f"{facts['detect']['delta_corr'][str(b)]*100:.1f},"
            f"{facts['false_accept_point']['delta_corr'][str(b)]*100:.1f},"
            f"{facts['false_accept_ci']['delta_corr'][str(b)]*100:.1f}"
        )
    write("gates.csv", header, rows)

    # --- 4. required sample size ------------------------------------------
    header = "margin,tasks"
    rows = [f"{row['margin']*100:.0f},{row['median_tasks']:.0f}" for row in facts["power"]]
    write("power.csv", header, rows)

    _write_tex(facts)
    print(f"wrote figures to {FIGDIR}")
    return 0


def _write_tex(facts: dict) -> None:
    # ---- detection figure -------------------------------------------------
    (FIGDIR / "fig-detection.tex").write_text(
        r"""\begin{figure}[t]
  \centering
  \begin{tikzpicture}
    \begin{axis}[
      width=\columnwidth, height=4.3cm,
      xlabel={Paired rollouts (tasks)},
      ylabel={Harmful updates detected (\%)},
      xmin=0, xmax=420, ymin=0, ymax=100,
      grid=major, grid style={gray!18},
      legend style={font=\scriptsize, at={(0.02,0.98)}, anchor=north west,
                    legend columns=2, draw=gray!30, fill=white,
                    fill opacity=0.92, text opacity=1,
                    /tikz/every even column/.append style={column sep=5pt}},
      tick label style={font=\scriptsize},
      label style={font=\scriptsize},
    ]
      \addplot+[mark=*, thick, blue!70!black] table[x=budget,y=random]
        {figures/data/detection.csv};
      \addplot+[mark=triangle*, thick, red!70!black] table[x=budget,y=cheapest]
        {figures/data/detection.csv};
      \addplot+[mark=diamond*, thick, orange!80!black] table[x=budget,y=informative]
        {figures/data/detection.csv};
      \addplot+[mark=pentagon*, thick, green!45!black] table[x=budget,y=delta_corr]
        {figures/data/detection.csv};
      \legend{random, cheapest, sensitivity, DeltaSelect}
    \end{axis}
  \end{tikzpicture}
  \caption{Detection of harmful updates against audit size for four of the
  nine policies; \cref{tab:policy-grid} reports all of them. Every policy sees
  the same \NumPairs{} updates, so the curves differ only in which tasks each
  policy buys. Interval gate, $\delta=2$\,pp.}
  \Description{Line chart of detection rate against number of paired rollouts
  for four selection policies. Sensitivity-ranked and DeltaSelect-style
  selection rise fastest; cheapest-first stays near zero until most of the
  suite is sampled.}
  \label{fig:detection}
\end{figure}
"""
    )

    # ---- power figure -----------------------------------------------------
    (FIGDIR / "fig-power.tex").write_text(
        r"""\begin{figure}[t]
  \centering
  \begin{tikzpicture}
    \begin{axis}[
      width=\columnwidth, height=4.2cm,
      xlabel={True regression (pp)},
      ylabel={Tasks for 80\% power},
      ymode=log, log basis y=10,
      xmin=0.8, xmax=11, ymin=100, ymax=30000,
      grid=major, grid style={gray!18},
      tick label style={font=\scriptsize}, label style={font=\scriptsize},
      legend style={font=\scriptsize, at={(0.5,-0.38)}, anchor=north,
                    draw=none, fill=none, legend columns=2},
      ytick={100,1000,10000},
      yticklabels={100,1{,}000,10{,}000},
    ]
      \addplot+[mark=*, thick, blue!70!black] table[x=margin,y=tasks]
        {figures/data/power.csv};
      \addplot+[mark=none, thick, red!70!black, dashed, domain=0.8:11]
        {500};
      \legend{median update, 500-task suite}
    \end{axis}
  \end{tikzpicture}
  \caption{The floor a suite imposes. Required sample size for a two-sided
  paired test at 80\% power, computed from each update's observed per-task
  variance. Below roughly 5\,pp the requirement exceeds the size of the suite
  itself, so no sampling budget can certify the result.}
  \Description{Log-scale line chart of required task count against true
  regression size, with a horizontal line at 500 tasks. The requirement drops
  below 500 only for regressions larger than about five percentage points.}
  \label{fig:power}
\end{figure}
"""
    )

if __name__ == "__main__":
    raise SystemExit(main())
