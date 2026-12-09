# ============================================================================
#  latexmkrc -- compiler configuration
#
#  The output directory is supplied on the command line by the Makefile
#  (`-cd -outdir=../build`), so this file only configures *how* we compile.
#
#  Preferred entry point:  make
#  Manual:                 latexmk -pdf -cd -outdir=../build paper/main.tex
# ============================================================================

# pdflatex. Change to 4 for lualatex, 5 for xelatex if you switch engines.
$pdf_mode = 1;

# Run BibTeX/Biber automatically when the .bib changes.
$bibtex_use = 2;

# Keep compiling until cross-references and the bibliography settle.
$max_repeat = 6;

# Non-interactive, line-error output, with SyncTeX for editor navigation.
$pdflatex = 'pdflatex -interaction=nonstopmode -file-line-error -synctex=1 %O %S';

# Auxiliary extensions removed by `latexmk -c` (never removes the PDF).
$clean_ext = 'aux bbl blg fdb_latexmk fls log out run.xml synctex.gz toc bcf';

$synctex = 1;
