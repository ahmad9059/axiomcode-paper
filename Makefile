# ============================================================================
#  Harness audit -- paper build and study pipeline
#  Targets:
#    make            build the PDF into build/main.pdf
#    make clean      remove auxiliaries (keeps the PDF)
#    make distclean  remove build/ entirely
#    make watch      rebuild on file changes
#    make bibcheck   validate the .bib file parses and is complete
#    make lint       check for unused/undefined references and TODOs
#    make release    build a clean, submission-ready PDF
# ============================================================================

SHELL   := /bin/bash
MAIN    := research/paper/main.tex
OUTDIR  := build
PDF     := $(OUTDIR)/main.pdf
LATEXMK := latexmk
LATEXMKFLAGS := -pdf -cd -outdir=../../$(OUTDIR) -interaction=nonstopmode -file-line-error

.PHONY: all build clean distclean watch bibcheck lint release open anon help \
        fetch corpus study test docker-study review

PY     ?= python3
STUDY  := research/study

all: build

help:
	@echo "Targets: build clean distclean watch bibcheck lint release open"

open: build
	@xdg-open $(PDF) >/dev/null 2>&1 &

# Double-blind version: hides authors, adds line numbers, withholds the
# artifact URL. Writes build/main-anon.pdf.
anon:
	@mkdir -p $(OUTDIR)
	$(LATEXMK) $(LATEXMKFLAGS) -jobname=main-anon -usepretex='\def\AnonBuild{1}' $(MAIN)
	@echo "==> PDF: $(OUTDIR)/main-anon.pdf"

# Whitelist only reproduction inputs and evidence. No Git, author metadata,
# raw checkouts, manuscript source, local caches, or private review history.
review: anon
	tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner \
	  --exclude=__pycache__ --exclude=.pytest_cache \
	  -czf $(OUTDIR)/anonymous-artifact.tar.gz Makefile research/README.md research/DATA_NOTICE.md \
	  research/docs/methodology.md research/notes/pre-registration.md \
	  research/study research/data/corpus research/data/corpus_lite \
	  research/data/results research/paper/{figures,tables,preamble/numbers.tex}
	@sha256sum $(OUTDIR)/anonymous-artifact.tar.gz

build:
	@mkdir -p $(OUTDIR)
	$(LATEXMK) $(LATEXMKFLAGS) $(MAIN)
	@echo "==> PDF: $(PDF)"

watch:
	$(LATEXMK) $(LATEXMKFLAGS) -pvc $(MAIN)

clean:
	$(LATEXMK) -c -cd -outdir=../../$(OUTDIR) $(MAIN) || true

distclean:
	rm -rf $(OUTDIR)

bibcheck: build
	@echo "==> Duplicate keys"
	@grep -oE '^@[a-zA-Z]+\{[^,]+' research/paper/bibliography/references.bib \
	  | sed 's/.*{//' | sort | uniq -d | sed 's/^/  DUPLICATE: /' || true
	@echo "==> BibTeX warnings (missing fields, etc.)"
	@grep -E "Warning--" $(OUTDIR)/main.blg 2>/dev/null | sed 's/^/  /' \
	  || echo "  (none)"
	@echo "==> Done"

lint:
	@echo "==> Undefined references"
	@grep -n "undefined" $(OUTDIR)/main.log 2>/dev/null || echo "  (no build log; run make first)"
	@echo "==> Open TODOs"
	@grep -rn "\\\\todo{" research/paper/sections | sed 's/^/  /' || echo "  (none)"
	@echo "==> Overfull/underfull boxes"
	@grep -c "Overfull" $(OUTDIR)/main.log 2>/dev/null || true

# --- study pipeline ---------------------------------------------------------

fetch:
	bash $(STUDY)/scripts/fetch_raw.sh

corpus:
	$(PY) $(STUDY)/scripts/00_build_corpus.py

study:
	$(PY) $(STUDY)/scripts/01_run.py
	$(PY) $(STUDY)/scripts/02_analyze.py
	$(PY) $(STUDY)/scripts/05_extended.py
	$(PY) $(STUDY)/scripts/03_figures.py
	$(PY) $(STUDY)/scripts/06_extended_tables.py
	$(PY) $(STUDY)/scripts/08_gate.py
	$(PY) $(STUDY)/scripts/09_iid.py
	$(PY) $(STUDY)/scripts/10_calibration.py
	$(PY) $(STUDY)/scripts/11_alternatives.py
	$(PY) $(STUDY)/scripts/04_numbers.py
	$(PY) $(STUDY)/scripts/07_validate.py
	@echo "==> tables and numbers regenerated"

test:
	cd $(STUDY) && PYTHONPATH=src $(if $(findstring /,$(PY)),$(abspath $(PY)),$(PY)) -m pytest tests -q

docker-study:
	docker build -t harness-audit $(STUDY)
	docker run --rm --user "$$(id -u):$$(id -g)" \
	  -v "$$PWD/research/data:/research/data" \
	  -v "$$PWD/research/paper:/research/paper" \
	  harness-audit

release: distclean
	@mkdir -p $(OUTDIR)
	$(LATEXMK) $(LATEXMKFLAGS) $(MAIN)
	@echo "==> Release PDF: $(PDF)"
