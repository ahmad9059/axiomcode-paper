# Harness-audit replay study

## Reviewer quick start

Run from the directory containing `Makefile`. The anonymous supplement includes
the analysis and generated evidence; the manuscript is supplied separately.
For a dependency-free price check, run `python3 research/study/scripts/check_costs.py`.
It lists the excluded reporters, checks donor IDs and counts, and recomputes
the fixed price and class means from stored task prices and pair costs.
To rebuild the underlying medians from raw records use `make fetch` and
`make corpus` with the study environment.

`make docker-study` builds the locked environment, runs the tests and
regenerates the results. For a local Python 3.14 environment:

```sh
python3 -m venv .venv
.venv/bin/pip install -r research/study/requirements.lock
make test PY=.venv/bin/python
make study PY=.venv/bin/python
```

The replay needs neither credentials nor raw trajectories. See `data/results/`
under `research/`: `facts.json` contains `boundary_cutoffs`, `sparse_accept`,
`completion`, and `masking`; `exact_sequential.csv` contains probabilities
and costs per pair; `extended.json` contains the post hoc `stress` results.
`study/src/harness_audit/boundary.py` computes cutoffs independently of outcomes.

This directory holds the empirical work behind the paper: a corpus of historical
same-model comparisons recovered from the SWE-bench archive, a replay that gives
nine task-selection policies the same comparisons at the same budgets, and the
analysis that turns their verdicts into error rates.

## Data provenance

Terms for redistributed data are in `DATA_NOTICE.md`.

| Input | Source | Pin |
|---|---|---|
| Submission archive | `github.com/SWE-bench/experiments` | commit `40f164d5b8f1d249bf95a6df8b74b577fd8e519d` |
| Verified task list | `SWE-bench/SWE-bench_Verified` (Hugging Face) | revision `78f471bf…`, SHA-256 `030cfd7f…` |
| Lite task list | `princeton-nlp/SWE-bench_Lite` (Hugging Face) | revision `6ec7bb89…`, SHA-256 `7a21f37b…` |

`study/scripts/fetch_raw.sh` downloads all three at these revisions and verifies the
checksums. The corpus builder refuses to run without the official task list, so
the benchmark population cannot silently fall back to the union of resolved
instances.

Two facts about the archive shape the loader:

1. `results.json` lists only resolved and no-generation instances. Every other
   task of the split is treated as evaluated and unresolved. This matches how
   leaderboard submissions are produced but cannot be verified from the archive.
2. A minority of submissions ship `per_instance_details.json` with per-task
   dollar cost. Of 39 complete records, 29 outside the paired pool supply prices.

## Pipeline

| Stage | Script | Output |
|---|---|---|
| fetch | `fetch_raw.sh` | `data/raw/` at pinned revisions |
| corpus | `00_build_corpus.py` | `data/corpus*/{systems,tasks,pairs}.csv`, `outcomes.parquet`, `provenance.json` |
| replay | `01_run.py` | `data/results/runs_*.parquet`, `seq_*.parquet`, `group_harm.csv`, `run_meta.json` |
| analysis | `02_analyze.py` | `data/results/facts.json`, per-comparison probabilities, summaries |
| robustness | `05_extended.py` | margin sweep, group-disjoint transfer, per-group detection, hypothesis verdicts |
| finite gate | `08_gate.py` | `gate.json`, `boundary_fixed.csv` (class costs, date reversal, flip rates, single-look grid) |
| iid scenarios | `09_iid.py` | `iid.json`, `iid_pairs.csv` (hypothetical independent draws) |
| ordering comparison | `10_calibration.py` | `calibration.json`, `calibration_pairs.csv`, `calibration_tails.csv` |
| same limit, other rules | `11_alternatives.py` | `alternatives.json`, `alternatives_pairs.csv` (schedule-wide cutoffs, betting tests) |
| figures | `03_figures.py` | `paper/figures/*.tex` and their CSV data |
| tables | `06_extended_tables.py`, `04_numbers.py` | `paper/tables/*.tex`, `paper/preamble/numbers.tex` |
| validate | `07_validate.py` | grid, cap, census and probability checks |

`make study` runs the replay through the tables; `make corpus` rebuilds the
corpora from `data/raw`.

## Corpus (Verified)

- 182 submission directories, 169 loaded, 165 inside the 15–95% resolve window
- 40 without a model identifier, 125 named, 84 model strings, 65 singletons
- 19 repeated model strings covering 60 systems, giving 120 comparisons
- 22 harmful, 81 useful, 17 neutral at a 2 pp margin; 3 decline by exactly 2 pp
- reference prices: median task \$0.19, full paired audit \$233

Lite, with the resolve rate computed against its 300 tasks: 58 named systems,
175 comparisons, 44 harmful, in 8 model groups (3 with harmful comparisons).

## Conventions

- Labels are effect-based and computed in integer arithmetic: harmful iff
  `net / N <= -margin`. The point gate uses the same inequality; the interval
  gate rejects iff its upper bound is `<= -margin`. At a census both gates
  return the label.
- Every policy is an ordering. Fixed budgets take a prefix, dollar budgets take
  the longest affordable prefix (never over the cap), and sequential audits
  walk the same ordering.
- Task statistics for a comparison come from comparisons sharing no system with
  it.
- Reported rates are single-audit probabilities, not majority votes. For
  random sampling they are exact (fixed budgets and sequential audits); other
  policies and dollar budgets average 20 seeded repetitions.
- Policy contrasts are tested at the model-group level (exact sign-flip test,
  Holm-adjusted).
- Replay seeds use comparison, policy and repetition IDs. Resampling stages
  specify their own fixed seeds.
