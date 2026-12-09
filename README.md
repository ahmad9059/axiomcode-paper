# AxiomCode — Research Paper

> **An LLM-Based Agent for End-to-End Software Engineering**
> Working draft. Anonymous submission.

This repository contains the LaTeX source for the AxiomCode paper, together
with the build tooling needed to produce a submission-ready PDF on any
machine.

---

## Quick start

```bash
# 1. Install a TeX distribution (see "Prerequisites" below)
make            # builds build/main.pdf
make watch      # rebuilds on save
make release    # clean rebuild, submission-ready PDF
make clean      # remove auxiliaries, keep the PDF
make distclean  # remove build/ entirely
make lint       # report undefined refs, open TODOs, overfull boxes
```

The PDF is written to **`build/main.pdf`**.

---

## Prerequisites

The paper uses **pdfLaTeX**, **BibTeX**, **latexmk**, and the **acmart**
document class (ACM sigconf format).

### Arch Linux

```bash
sudo pacman -S --needed \
  texlive-basic texlive-latex texlive-latexrecommended texlive-latexextra \
  texlive-fontsrecommended texlive-fontsextra texlive-bibtexextra \
  texlive-publishers texlive-science texlive-mathscience texlive-xetex \
  texlive-binextra biber
```

> `latexmk` is provided by **`texlive-binextra`** on Arch; `acmart.cls` by
> **`texlive-publishers`**; acmart's Libertine/Inconsolata fonts by
> **`texlive-fontsextra`**. If `which latexmk` fails, install that package.

### Debian / Ubuntu

```bash
sudo apt-get update
sudo apt-get install -y latexmk texlive-latex-recommended texlive-latex-extra \
  texlive-fonts-recommended texlive-bibtex-extra texlive-publishers biber
```

### macOS

```bash
brew install --cask mactex
# or a slimmer install:
brew install --cask basictex && sudo tlmgr install latexmk acmart booktabs
```

### Windows

Install [TeX Live](https://tug.org/texlive/) or
[MiKTeX](https://miktex.org/), then use `make` from Git Bash/WSL, or open the
folder in VS Code with the LaTeX Workshop extension.

---

## Repository layout

```
axiomcode-paper/
├── paper/
│   ├── main.tex                 # entry point; metadata + \input of sections
│   ├── preamble/
│   │   ├── packages.tex         # packages and listing styles
│   │   └── macros.tex           # notation, \sys, \todo, etc.
│   ├── sections/                # one file per section
│   │   ├── abstract.tex
│   │   ├── introduction.tex
│   │   ├── related-work.tex
│   │   ├── approach.tex
│   │   ├── experimental-setup.tex
│   │   ├── results.tex
│   │   ├── discussion.tex
│   │   ├── threats-to-validity.tex
│   │   ├── conclusion.tex
│   │   └── appendix.tex
│   ├── figures/                 # PDFs/PNGs; reference them here
│   ├── tables/                  # generated .tex table fragments
│   └── bibliography/
│       └── references.bib
├── build/                       # generated; git-ignored
├── docs/                        # notes, reviews, submission checklist
├── scripts/                     # helper scripts
├── .github/workflows/           # CI: compile PDF on push
├── .vscode/                     # LaTeX Workshop config
├── Makefile
├── latexmkrc
└── README.md
```

---

## Writing conventions

- **One section per file** in `paper/sections/`. Never hard-code section
  numbers or `\ref` labels — use `\label{sec:...}` and `\cref{...}`.
- **Macros over literals.** The system name is `\sys`
  (`\textsc{AxiomCode}`), so a rename is a one-line change in
  `preamble/macros.tex`.
- **Figures** go in `paper/figures/` (vector PDF preferred) and are
  referenced with `\includegraphics{figures/name}`.
- **Tables** go in `paper/tables/` as `.tex` fragments and are `\input`
  from the relevant section.
- **Citations** live only in `bibliography/references.bib`. Cite with
  `\cite{key}`; never cite a paper you have not read.
- **TODOs** use `\todo{...}` so `make lint` can find them all before
  submission.

---

## Continuous integration

`.github/workflows/build-pdf.yml` compiles the PDF on every push and pull
request using the official `texlive/texlive` container, fails the build on
unresolved references, and uploads `main.pdf` as a build artifact. Pushing a
`v*` tag attaches the PDF to the GitHub release.

---

## Submission checklist

See [`docs/submission-checklist.md`](docs/submission-checklist.md).

---

## License

Paper text and figures: © the authors. LaTeX build tooling: MIT.
