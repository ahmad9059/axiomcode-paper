#!/usr/bin/env python3
"""Generate the paper's data figures as pgfplots sources.

pgfplots keeps the figures in the manuscript's fonts, and every plotted number
is written to a CSV under ``paper/figures/data``. All rates are plotted in
percent: values are multiplied by 100 here, never in the TeX source.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parent / "data/results"
FIGDIR = ROOT.parent / "paper/figures"
CSVDIR = FIGDIR / "data"

DETECTION_POLICIES = ["random", "cheapest", "informative", "delta_corr"]
COVERAGE_POLICIES = ["random", "stratified", "informative", "delta_corr", "cost_weighted"]


def write(name: str, header: list[str], rows: list[list]) -> None:
    lines = [",".join(header)] + [",".join(str(v) for v in row) for row in rows]
    (CSVDIR / name).write_text("\n".join(lines) + "\n")


def main() -> int:
    CSVDIR.mkdir(parents=True, exist_ok=True)
    facts = json.loads((DATA / "facts.json").read_text())
    T = facts["tasks"]["ci"]
    budgets = [str(b) for b in facts["budgets"]]

    write("detection.csv", ["budget"] + DETECTION_POLICIES,
          [[b] + [f"{T['detect'][p][b] * 100:.1f}" for p in DETECTION_POLICIES] for b in budgets])
    write("coverage.csv", ["budget"] + COVERAGE_POLICIES,
          [[b] + [f"{T['coverage'][p][b] * 100:.1f}" for p in COVERAGE_POLICIES] for b in budgets])
    write("power.csv", ["decline", "tasks"],
          [[f"{r['decline'] * 100:.1f}", f"{r['median_tasks']:.0f}"] for r in facts["power"]])

    _detection_tex()
    _coverage_tex()
    _power_tex(facts["corpus"]["n_tasks"])
    for stale in ("fig-frontier.tex", "data/frontier.csv"):
        (FIGDIR / stale).unlink(missing_ok=True)
    print(f"wrote figures to {FIGDIR}")
    return 0


AXIS = r"""      width=\columnwidth, height=4.1cm,
      grid=major, grid style={gray!18},
      tick label style={font=\scriptsize}, label style={font=\scriptsize},
      legend style={font=\scriptsize, legend columns=3, draw=none, fill=none,
                    at={(0.5,-0.36)}, anchor=north,
                    /tikz/every even column/.append style={column sep=6pt}},"""


def _detection_tex() -> None:
    (FIGDIR / "fig-detection.tex").write_text(
        r"""\begin{figure}[t]
  \centering
  \begin{tikzpicture}
    \begin{axis}[
""" + AXIS + r"""
      xlabel={Paired rollouts (tasks)},
      ylabel={Harmful changes rejected (\%)},
      xmin=0, xmax=420, ymin=0, ymax=100,
    ]
      \addplot+[mark=*, thick, blue!70!black] table[x=budget,y=random]
        {figures/data/detection.csv};
      \addplot+[mark=triangle*, thick, red!70!black] table[x=budget,y=cheapest]
        {figures/data/detection.csv};
      \addplot+[mark=diamond*, thick, orange!80!black] table[x=budget,y=informative]
        {figures/data/detection.csv};
      \addplot+[mark=pentagon*, thick, green!45!black] table[x=budget,y=delta_corr]
        {figures/data/detection.csv};
      \legend{random, cheapest, sensitivity, abs. correlation}
    \end{axis}
  \end{tikzpicture}
  \caption{Detection of harmful changes against audit size, interval gate,
  $\delta=2$\,pp, for four of the nine policies (\cref{tab:policy-grid} has
  all of them). Each point is the mean single-audit probability over the
  \NumHarmful{} harmful comparisons.}
  \Description{Line chart of detection rate against number of paired rollouts
  for four selection policies. Ranked policies rise faster at small budgets;
  cheapest-first stays lowest.}
  \label{fig:detection}
\end{figure}
"""
    )


def _coverage_tex() -> None:
    (FIGDIR / "fig-coverage.tex").write_text(
        r"""\begin{figure}[t]
  \centering
  \begin{tikzpicture}
    \begin{axis}[
""" + AXIS + r"""
      xlabel={Paired rollouts (tasks)},
      ylabel={Interval covers suite effect (\%)},
      xmin=0, xmax=420, ymin=30, ymax=100,
    ]
      \addplot+[mark=*, thick, blue!70!black] table[x=budget,y=random]
        {figures/data/coverage.csv};
      \addplot+[mark=square*, thick, teal!70!black] table[x=budget,y=stratified]
        {figures/data/coverage.csv};
      \addplot+[mark=diamond*, thick, orange!80!black] table[x=budget,y=informative]
        {figures/data/coverage.csv};
      \addplot+[mark=pentagon*, thick, green!45!black] table[x=budget,y=delta_corr]
        {figures/data/coverage.csv};
      \addplot+[mark=o, thick, purple!70!black, dashed] table[x=budget,y=cost_weighted]
        {figures/data/coverage.csv};
      \addplot[gray, dashed, domain=0:420] {95};
      \legend{random, stratified, sensitivity, abs. correlation, cost-weighted}
    \end{axis}
  \end{tikzpicture}
  \caption{How often the 95\% interval contains the full-suite effect, over all
  \NumPairs{} comparisons. Random and stratified sampling stay near the nominal
  level; ranked policies do not, because they estimate the effect on the tasks
  they chose rather than on the suite.}
  \Description{Line chart of interval coverage against sample size. Random and
  stratified sampling stay near 95 percent; sensitivity-ranked and
  absolute-correlation selection fall to between 50 and 75 percent.}
  \label{fig:coverage}
\end{figure}
"""
    )


def _power_tex(population: int) -> None:
    (FIGDIR / "fig-power.tex").write_text(
        r"""\begin{figure}[t]
  \centering
  \begin{tikzpicture}
    \begin{axis}[
""" + AXIS + r"""
      xlabel={True decline (pp)},
      ylabel={Projected tasks},
      xmin=2, xmax=16, ymin=0, ymax=""" + str(population + 20) + r""",
    ]
      \addplot+[mark=*, thick, blue!70!black] table[x=decline,y=tasks]
        {figures/data/power.csv};
      \addplot[red!70!black, dashed, thick, domain=2:16] {""" + str(population) + r"""};
      \legend{median comparison, suite size}
    \end{axis}
  \end{tikzpicture}
  \caption{Projected sample for the interval gate to reject a decline with 80\%
  power, assuming uniform random sampling without replacement, a normal
  approximation, and each comparison's observed per-task variance. As the
  decline approaches the 2\,pp margin, the projection approaches the census.}
  \Description{Line chart of projected tasks against true decline. The
  projection is close to 500 tasks for declines just beyond 2 percentage points
  and falls to under 100 tasks for a 15 point decline.}
  \label{fig:power}
\end{figure}
"""
    )


if __name__ == "__main__":
    raise SystemExit(main())
