# How Cheap Can a Harness Audit Be?

> Budget-Constrained Detection of Harmful Coding-Agent Harness Changes
> Ahmad Hassan and Javeria Jabeen, Muhammad Nawaz Shareef University of
> Agriculture, Multan.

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
make clean      # remove auxiliaries, keep the PDF
make distclean  # remove build/
make lint       # unresolved refs, TODOs, overfull boxes
```

The manuscript lives in `research/paper/`. The build output is `build/main.pdf`.

## Reproduce the results

The derived corpus is committed, so the simulation can be re-run without the
150 MB archive:

```bash
python3 -m venv .venv
.venv/bin/pip install -r research/study/requirements.txt
make study PY=.venv/bin/python   # rerun the grid, analysis, figures and tables
make test  PY=.venv/bin/python
```

To rebuild the corpus from source you need the archive and the two benchmark
metadata files:

```bash
cd research/data/raw
git clone --depth 1 https://github.com/SWE-bench/experiments.git swe-bench-experiments
# plus the Verified and Lite metadata parquet files (see 00_build_corpus.py)
cd ../../..
make corpus
```

Everything is deterministic: seeds are derived from fold, update and policy
identifiers, and a re-run reproduces the tables bit for bit.

### Docker

```bash
make docker-study
```

builds the study image and re-runs the analysis inside it.

## Layout

```
research/
  info.md                     research brief that scoped the study
  paper/                      manuscript (ACM sigconf)
    main.tex
    preamble/{packages,macros,numbers}.tex
    sections/                 one file per section
    figures/                  pgfplots/TikZ sources and their CSV data
    tables/                   generated table fragments
    bibliography/references.bib
  study/
    src/harness_audit/        corpus, policies, gates, runner, analysis
    scripts/                  numbered pipeline stages (00..04)
    tests/                    unit tests
    Dockerfile
  data/
    corpus/                   derived Verified corpus (committed)
    corpus_lite/              Lite replication (committed)
    results/                  decision grid, facts.json, figure data
    raw/                      archive checkout (not committed)
  docs/                       methodology, submission checklist
  notes/                      pre-registration and decision log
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

Python 3.11 or newer with the packages in `research/study/requirements.txt` for
the study pipeline.

## Conventions

- One section per file under `research/paper/sections/`.
- Measured numbers are LaTeX macros generated into
  `research/paper/preamble/numbers.tex`; never hard-code a result in prose.
- Citations go in `research/paper/bibliography/references.bib`; arXiv-only
  entries are marked as preprints in the text.
- `make study` regenerates tables and numbers after any change to the
  simulation.
