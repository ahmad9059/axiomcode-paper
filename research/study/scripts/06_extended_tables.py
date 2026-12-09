#!/usr/bin/env python3
"""Tables and figures for the robustness analyses in ``05_extended.py``."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT.parent / "data/results"
PAPER = ROOT.parent / "paper"
TABLES = PAPER / "tables"
FIGS = PAPER / "figures"

NAMES = {
    "random": "Random",
    "stratified": "Stratified",
    "cheapest": "Cheapest",
    "priciest": "Priciest",
    "hardest": "Hardest",
    "informative": "Sensitivity",
    "delta_corr": "DeltaSelect",
    "strat_inf": "Strat.+sens.",
    "neyman": "Cost-aware",
}


def main() -> int:
    facts = json.loads((RES / "facts.json").read_text())
    ext = json.loads((RES / "extended.json").read_text())
    strata = pd.DataFrame(facts["strata"])
    sweep = pd.DataFrame(ext["margin_sweep"])
    clusters = pd.DataFrame(ext["cluster_bootstrap"])
    frontier = pd.read_csv(RES / "frontier.csv")

    _recommendation_table(facts, strata)
    _margin_table(sweep)
    _cluster_table(clusters)
    _hypothesis_table(ext["hypotheses"])
    _frontier_figure(frontier)
    print("extended tables written")
    return 0


def _recommendation_table(facts: dict, strata: pd.DataFrame) -> None:
    bands = [("large", r"$>10$"), ("clearly", r"5--10"), ("just", r"2--5"), ("inside", r"$\le 2$")]
    costs = facts["cost_usd"]["delta_corr"]
    lines = [
        r"\begin{tabular}{rrrrrr}",
        r"\toprule",
        r"Rollouts & Cost & $>10$\,pp & 5--10\,pp & 3--5\,pp & $<3$\,pp \\",
        r"\midrule",
    ]
    for budget in (25, 50, 100, 200, 400):
        cells = []
        for key, _ in bands:
            row = strata[(strata.rule == "ci") & (strata.stratum == key)
                         & (strata.budget == budget)]
            cells.append(f"{float(row['detect'].iloc[0]) * 100:.0f}" if len(row) else "--")
        lines.append(
            f"{budget} & \\${float(costs[str(budget)]):.0f} & " + " & ".join(cells) + r" \\"
        )
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "recommend.tex").write_text("\n".join(lines) + "\n")


def _margin_table(sweep: pd.DataFrame) -> None:
    lines = [
        r"\begin{tabular}{lrrrr}",
        r"\toprule",
        r"Margin $\delta$ & 25 & 50 & 100 & 200 \\",
        r"\midrule",
    ]
    for margin in (0.01, 0.02, 0.03, 0.05):
        part = sweep[(sweep.policy == "delta_corr") & (sweep.rule == "ci")
                     & (sweep.margin == margin)]
        cells = [f"{float(part[part.budget == b]['detect'].iloc[0]) * 100:.0f}"
                 for b in (25, 50, 100, 200)]
        lines.append(f"{margin * 100:.0f}\\,pp & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "margin.tex").write_text("\n".join(lines) + "\n")


def _cluster_table(clusters: pd.DataFrame) -> None:
    lines = [
        r"\begin{tabular}{lrrr}",
        r"\toprule",
        r"Policy & 50 tasks & 100 tasks & 200 tasks \\",
        r"\midrule",
    ]
    for policy in ("random", "informative", "delta_corr", "cheapest"):
        cells = []
        for budget in (50, 100, 200):
            row = clusters[(clusters.policy == policy) & (clusters.budget == budget)]
            cells.append(
                f"{float(row.detect.iloc[0]) * 100:.0f} "
                f"[{float(row.lo.iloc[0]) * 100:.0f}, {float(row.hi.iloc[0]) * 100:.0f}]"
            )
        lines.append(f"{NAMES[policy]} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "cluster.tex").write_text("\n".join(lines) + "\n")


def _tex(text: str) -> str:
    return text.replace("%", r"\%").replace("$", r"\$")


def _hypothesis_table(hypotheses: list[dict]) -> None:
    lines = [
        r"\begin{tabular}{@{}p{5mm}p{35mm}p{40mm}@{}}",
        r"\toprule",
        r" & Hypothesis & Outcome \\",
        r"\midrule",
    ]
    for row in hypotheses:
        lines.append(
            f"{row['id']} & {_tex(row['claim'])} & {row['result'].capitalize()}: "
            f"{_tex(row['evidence'])} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "hypotheses.tex").write_text("\n".join(lines) + "\n")


def _frontier_figure(frontier: pd.DataFrame) -> None:
    pivot = frontier.pivot(index="budget", columns="policy", values="detect").reset_index()
    pivot.to_csv(FIGS / "data/frontier.csv", index=False)
    (FIGS / "fig-frontier.tex").write_text(
        r"""\begin{figure}[t]
  \centering
  \begin{tikzpicture}
    \begin{axis}[
      width=\columnwidth, height=4.3cm,
      xmode=log, log basis x=10,
      xlabel={Spend (USD)},
      ylabel={Harmful updates detected (\%)},
      xmin=8, xmax=450, ymin=0, ymax=100,
      xtick={10,25,50,100,200,400},
      xticklabels={10,25,50,100,200,400},
      grid=major, grid style={gray!18},
      legend style={font=\scriptsize, at={(0.98,0.04)}, anchor=south east,
                    legend columns=1, draw=gray!30, fill=white,
                    fill opacity=0.92, text opacity=1},
      tick label style={font=\scriptsize}, label style={font=\scriptsize},
    ]
      \addplot+[mark=*, thick, blue!70!black] table[x=budget,y=random]
        {figures/data/frontier.csv};
      \addplot+[mark=triangle*, thick, red!70!black] table[x=budget,y=cheapest]
        {figures/data/frontier.csv};
      \addplot+[mark=diamond*, thick, orange!80!black] table[x=budget,y=informative]
        {figures/data/frontier.csv};
      \addplot+[mark=pentagon*, thick, green!45!black] table[x=budget,y=delta_corr]
        {figures/data/frontier.csv};
      \legend{random, cheapest, sensitivity, DeltaSelect}
    \end{axis}
  \end{tikzpicture}
  \caption{Detection under matched spend. The same money buys a different
  amount of evidence depending on which tasks are bought. Interval gate,
  $\delta=2$\,pp.}
  \Description{Line chart of detection against dollars spent for four
  policies; sensitivity-ranked and DeltaSelect-style selection reach high
  detection at a fraction of the spend of random sampling.}
  \label{fig:frontier}
\end{figure}
"""
    )


if __name__ == "__main__":
    raise SystemExit(main())
