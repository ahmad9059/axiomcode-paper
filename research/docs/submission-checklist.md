# Submission go/no-go, v1.6.1

Named review: `build/main.pdf`. Double-blind review: `build/main-anon.pdf` and
`build/anonymous-artifact.tar.gz`. Build with `make release`, then `make review`.
Do not send the repository or the named PDF for anonymous review; the public
repository can be found by title.

| Gate | Check | Status |
|---|---|---|
| Citations | 31 cited, 31 in the bibliography, DOI and arXiv records checked where they exist. Claims checked against full text, except abstract only for Agresti and Min, Hsueh et al. and Sidik, and bibliographic record only for Holm, Cohen, and Efron and Tibshirani | GO |
| Originality | 0.33% of words fall in shared runs of six or more with the cited sources, mostly ACM category labels and standard terms; close paraphrases rewritten | GO (local check against cited sources only) |
| Method | Boundary proof, exact calibration, comparison at equal error, betting tests and enumeration tests; an independent AI-assisted reading found twelve issues, all resolved | GO |
| Numbers | Results in prose are generated macros; `07_validate.py` and the test suite pass | GO |
| Artifact | Docker replay reproduces every table, macro, figure file and result (only the recorded Python patch version differs); data notice; no author identifiers in the anonymous files | GO |
| Layout | 10 pages, no overfull boxes, unresolved references or BibTeX warnings | GO |
| Similarity report | Run iThenticate or Turnitin through the university or venue. Exclude the bibliography and the public repository | AUTHORS |
| Declarations | Funding, competing interests, author contributions, AI use, final approval by both authors | AUTHORS |
| Venue | Template, page limit, anonymity and artifact rules | AUTHORS |
| Data terms | Decide whether to ask the SWE-bench maintainers about redistributing derived outcomes | AUTHORS |
