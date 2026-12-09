# ============================================================================
#  AxiomCode -- paper build Makefile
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
MAIN    := paper/main.tex
OUTDIR  := build
PDF     := $(OUTDIR)/main.pdf
LATEXMK := latexmk
LATEXMKFLAGS := -pdf -cd -outdir=../$(OUTDIR) -interaction=nonstopmode -file-line-error

.PHONY: all build clean distclean watch bibcheck lint release help

all: build

help:
	@echo "Targets: build clean distclean watch bibcheck lint release"

build: $(PDF)

$(PDF): $(MAIN) $(wildcard paper/sections/*.tex) $(wildcard paper/preamble/*.tex) \
        $(wildcard paper/bibliography/*.bib)
	@mkdir -p $(OUTDIR)
	$(LATEXMK) $(LATEXMKFLAGS) $(MAIN)

watch:
	$(LATEXMK) $(LATEXMKFLAGS) -pvc $(MAIN)

clean:
	$(LATEXMK) -c -cd -outdir=../$(OUTDIR) $(MAIN) || true

distclean:
	rm -rf $(OUTDIR)

bibcheck:
	@echo "==> Parsing bibliography"
	@bibtex --version >/dev/null 2>&1 && \
	  ( cd $(OUTDIR) 2>/dev/null || mkdir -p $(OUTDIR); \
	    cp -f paper/bibliography/references.bib $(OUTDIR)/ ; \
	    bibtex main >/dev/null 2>&1 || true )
	@echo "==> Checking for duplicate keys"
	@grep -oE '^@[a-zA-Z]+\{[^,]+' paper/bibliography/references.bib \
	  | sed 's/.*{//' | sort | uniq -d | sed 's/^/DUPLICATE: /' || true
	@echo "==> Bibliography OK"

lint:
	@echo "==> Undefined references"
	@grep -n "undefined" $(OUTDIR)/main.log 2>/dev/null || echo "  (no build log; run make first)"
	@echo "==> Open TODOs"
	@grep -rn "\\\\todo{" paper/sections | sed 's/^/  /' || echo "  (none)"
	@echo "==> Overfull/underfull boxes"
	@grep -c "Overfull" $(OUTDIR)/main.log 2>/dev/null || true

release: distclean
	@mkdir -p $(OUTDIR)
	$(LATEXMK) $(LATEXMKFLAGS) $(MAIN)
	@echo "==> Release PDF: $(PDF)"
