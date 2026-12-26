# How Cheap Can a Harness Audit Be?

> A Finite-Suite Replay of Coding-Agent Regression Decisions
> Ahmad Hassan and Javeria Jabeen, MNS University of Agriculture, Multan,
> Pakistan.

`v1.6.1-artifact` corrects one sentence on run-to-run variation, two web
references and minor wording; results are the same as in v1.6.
`v1.6-artifact` compares rules at equal error. With the whole 2.5% limit in use,
the discordance score and an exactly calibrated Wald rule both average 192
tasks and defer 52% and 59% of neutral pairs; a betting test costs about the
same. This revises the larger gap reported in v1.5. It also corrects several
citations, cites earlier exact tests for matched pairs and adds a data notice.
`v1.5-artifact` compares two scores under identical exact calibration.
On harmful pairs calibrated Wald detects 61.50% versus 60.62% for the
discordance score, but on neutral pairs it defers 84% versus 57%.
`v1.4-artifact` clarifies the missed regressions, date ordering and matched
savings and adds a dependency-free price check (`python3 research/study/scripts/check_costs.py`).
`v1.3-artifact` adds matched fixed audits, class-specific budgets, a flip-rate
sweep, reversed date ties and a separate iid calibration. `v1.2-artifact`
introduced finite-suite boundary calibration, temporal checks,
independent prices and a joint permutation analysis. `v1.0-artifact` and
`v1.1-artifact` preserve earlier analyses. See `research/notes/pre-registration.md`
for the amendment history.

This repository contains the manuscript, the replay corpus builder, and the
simulation that produces every number in the paper. The pipeline needs no model
access: it replays per-instance outcomes archived by the SWE-bench project.

---

## Build the PDF

```bash
make            # -> build/main.pdf
make open       # build, then open
make watch      # rebuild on save
make release    # clean rebuild
make anon       # double-blind version -> build/main-anon.pdf
make review     # also produce build/anonymous-artifact.tar.gz (GNU tar)
make clean      # remove auxiliaries, keep the PDF
make distclean  # remove build/
make lint       # unresolved refs, TODOs, overfull boxes
```

The manuscript lives in `research/paper/`. The build output is `build/main.pdf`.

## Reproduce the results

The derived corpus is committed, so the replay can be re-run without the raw
archive:

```bash
python3 -m venv .venv
.venv/bin/pip install -r research/study/requirements.lock
make test  PY=.venv/bin/python
make study PY=.venv/bin/python   # replay, analysis, figures, tables, numbers
make                             # rebuild the PDF
```

To rebuild the corpus from the raw sources at the exact revisions used:

```bash
make fetch    # archive at commit 40f164d, task lists at pinned revisions, SHA-256 checked
make corpus PY=.venv/bin/python
```

Everything is deterministic: seeds are derived from comparison, policy, and
repetition identifiers, and a re-run reproduces every table.

### Docker

```bash
make docker-study
```

builds a Python 3.14 image from `requirements.lock`, runs the tests, and
regenerates the tables, figure data and numeric macros in the mounted folders.

## Licence and data

The MIT licence covers the code. Outcome data derived from the SWE-bench
archive keep their original terms; see `research/DATA_NOTICE.md`.

## Layout

```
research/
  paper/                      manuscript (ACM sigconf)
    main.tex
    preamble/{packages,numbers}.tex
    sections/                 one file per section
    figures/                  pgfplots/TikZ sources and their CSV data
    tables/                   generated table fragments
    bibliography/references.bib
  study/
    src/harness_audit/        corpus, policies, gates, runner, analysis
    scripts/                  fetch_raw.sh and pipeline stages 00..11
    tests/                    unit tests, including the audit regressions
    requirements.lock         exact package versions
    Dockerfile
  data/
    corpus/                   derived Verified corpus (committed)
    corpus_lite/              Lite replication (committed)
    results/                  replay grid, facts.json, robustness outputs
    raw/                      pinned raw inputs (not committed; make fetch)
  docs/                       methodology, audit responses, checklist
  notes/                      study plan and amendment history
```

## Prerequisites

pdfLaTeX, BibTeX, latexmk and the `acmart` class.

*Arch Linux*

```bash
sudo pacman -S --needed \
  texlive-basic texlive-latex texlive-latexrecommended texlive-latexextra \
  texlive-fontsrecommended texlive-fontsextra texlive-bibtexextra \
  texlive-publishers texlive-science texlive-mathscience texlive-xetex \
  texlive-binextra biber
```

*Debian / Ubuntu*

```bash
sudo apt-get install -y latexmk texlive-latex-recommended texlive-latex-extra \
  texlive-fonts-recommended texlive-bibtex-extra texlive-publishers biber
```

*macOS*

```bash
brew install --cask mactex
```

Python 3.14 with `research/study/requirements.lock` reproduces the paper
exactly; `requirements.txt` lists the minimum versions.

## Conventions

- One section per file under `research/paper/sections/`.
- Measured numbers are LaTeX macros generated into
  `research/paper/preamble/numbers.tex`; never hard-code a result in prose.
- Citations go in `research/paper/bibliography/references.bib`; arXiv-only
  entries are marked as preprints in the text.
- `make study` regenerates tables and numbers after any change to the
  simulation.
