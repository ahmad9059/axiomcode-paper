#!/usr/bin/env python3
"""Tables for the robustness analyses: group-level contrasts, margin sweep, and
study-hypothesis verdicts."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT.parent / "data/results"
TABLES = ROOT.parent / "paper/tables"

NAMES = {
    "random": "Random", "stratified": "Stratified", "cheapest": "Cheapest first",
    "priciest": "Priciest first", "hardest": "Hardest first", "informative": "Sensitivity",
    "delta_corr": "Abs. correlation", "strat_inf": "Strat.\\ + sensitive",
    "cost_weighted": "Cost-weighted",
}


def tex(text: str) -> str:
    return text.replace("%", r"\%").replace("$", r"\$").replace("_", r"\_")


def pfmt(value: float) -> str:
    return "$<$0.001" if value < 0.001 else f"{value:.2f}"


def main() -> int:
    facts = json.loads((RES / "facts.json").read_text())
    ext = json.loads((RES / "extended.json").read_text())
    _contrast_table(facts)
    _margin_table(pd.DataFrame(ext["margin_sweep"]))
    _hypothesis_table(ext["hypotheses"])
    print("robustness tables written")
    return 0


def _contrast_table(facts: dict) -> None:
    detect = {(r["a"], int(r["budget"])): r for r in facts["contrasts_detect"]}
    correct = {(r["a"], int(r["budget"])): r for r in facts["contrasts_correct"]}
    lines = [
        r"\begin{tabular}{l r r r r r}",
        r"\toprule",
        r" & & \multicolumn{2}{c}{Harmful detected} & \multicolumn{2}{c}{Correct verdict} \\",
        r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}",
        r"Policy vs random & $k$ & pp [95\% CI] & $p$ & pp [95\% CI] & $p$ \\",
        r"\midrule",
    ]
    order = ["stratified", "cost_weighted", "informative", "delta_corr", "strat_inf",
             "cheapest", "priciest", "hardest"]

    def signed(x: float) -> str:
        value = int(round(x * 100))
        return f"$-${abs(value)}" if value < 0 else f"+{value}"

    def cell(r: dict) -> str:
        return f"{signed(r['group_diff'])} [{signed(r['ci_lo'])}, {signed(r['ci_hi'])}]"

    for policy in order:
        for budget in (50, 200):
            d, c = detect[(policy, budget)], correct[(policy, budget)]
            lines.append(
                f"{NAMES[policy]} & {budget} & {cell(d)} & {pfmt(d['p_holm'])} & "
                f"{cell(c)} & {pfmt(c['p_holm'])} \\\\"
            )
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "contrasts.tex").write_text("\n".join(lines) + "\n")


def _margin_table(sweep: pd.DataFrame) -> None:
    lines = [
        r"\begin{tabular}{lr rrr rrr}",
        r"\toprule",
        r" & & \multicolumn{3}{c}{Random} & \multicolumn{3}{c}{Abs. correlation} \\",
        r"\cmidrule(lr){3-5}\cmidrule(lr){6-8}",
        r"Margin & Harmful & 50 & 200 & 400 & 50 & 200 & 400 \\",
        r"\midrule",
    ]
    for margin in (0.01, 0.02, 0.03, 0.05):
        part = sweep[sweep.margin == margin]
        n = int(part.n_harmful.iloc[0])
        cells = []
        for policy in ("random", "delta_corr"):
            for b in (50, 200, 400):
                v = part[(part.policy == policy) & (part.budget == b)].detect
                cells.append(f"{float(v.iloc[0]) * 100:.0f}")
        lines.append(f"{margin * 100:.0f}\\,pp & {n} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "margin.tex").write_text("\n".join(lines) + "\n")


def _hypothesis_table(hypotheses: list[dict]) -> None:
    lines = [
        r"\begin{tabular}{@{}>{\raggedright\arraybackslash}p{4mm}"
        r">{\raggedright\arraybackslash}p{27mm}"
        r">{\raggedright\arraybackslash}p{17mm}"
        r">{\raggedright\arraybackslash}p{27mm}@{}}",
        r"\toprule",
        r" & Hypothesis & Verdict & Evidence \\",
        r"\midrule",
    ]
    for row in hypotheses:
        if row["id"] == "H4":
            lines.append(r"H4 & Small declines need most tasks & Projection only & "
                         r"Median Wald: \PowerThreePp/500 at 3\,pp; see \cref{sec:floor} \\")
            continue
        lines.append(
            f"{row['id']} & {tex(row['claim'])} & {tex(row['result'].capitalize())} & "
            f"{tex(row['evidence'])} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "hypotheses.tex").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
