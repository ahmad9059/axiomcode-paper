# Harness-audit replay study

This directory holds the empirical work behind the paper: a corpus of real
harness updates recovered from public archives, a simulation that gives
selection policies the same updates at the same budget, and the analysis that
turns the decisions into error rates.

## Where the data comes from

SWE-bench archives every leaderboard submission in
`github.com/SWE-bench/experiments`: model, scaffold, and the instances the
system resolved on a fixed split. Two submissions that ran the same model but
different scaffolds are a real harness update with the model held fixed, and
the archive gives the full-suite effect for free.

Two details of the archive shape the loader:

1. `results.json` lists only resolved and no-generation instances. The loader
   treats the rest of the split as evaluated and unresolved, which is how
   leaderboard submissions are produced.
2. A minority of submissions ship `per_instance_details.json`, with an explicit
   boolean per instance and the recorded dollar cost. Those files are the only
   source of real per-task cost and are used to build the cost model.

## Pipeline

| Stage | Script | Output |
|---|---|---|
| corpus | `00_build_corpus.py` | `data/corpus/{systems,tasks,pairs}.csv`, `outcomes.parquet` |
| grid | `01_run.py` | `data/results/runs_*.parquet`, `group_harm.csv` |
| analysis | `02_analyze.py` | `data/results/facts.json` |
| figures | `03_figures.py` | `paper/figures/*.tex`, `paper/figures/data/*.csv` |
| numbers | `04_numbers.py` | `paper/preamble/numbers.tex`, `paper/tables/*.tex` |
| robustness | `05_extended.py` | margin sweep, cluster bootstrap, frontier, transfer |
| robustness tables | `06_extended_tables.py` | `paper/tables/{margin,cluster,hypotheses,recommend}.tex` |

Run everything with `make study` from the repository root.

## Corpus summary

- 500 SWE-bench Verified tasks in 12 repositories
- 169 archived systems; 19 model groups contain the 60 systems that can be paired
- 120 comparisons: 22 harmful, 81 useful, 17 neutral at a 2 pp margin
- 39 runs with real per-task dollar cost; median task \$0.22, full audit \$268

The Lite split supplies a replication corpus of 128 pairs on 300 tasks.

## Conventions

- A policy may use task metadata and outcomes from *other* updates, never the
  update it is judging; folds enforce this.
- Budgets are matched: the same number of paired rollouts, or the same dollars.
- Ground truth is the full-suite effect with a paired bootstrap interval.
  Harmful requires both a point effect of at least the margin and an interval
  that excludes zero.
- All randomness is seeded from fold, update and policy identifiers so results
  are reproducible bit for bit.
