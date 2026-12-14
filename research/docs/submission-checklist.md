# Submission checklist, v1.4

Use `build/main.pdf` for named review. For double-blind submission use
`build/main-anon.pdf` and, where separate supplements are permitted,
`build/anonymous-artifact.tar.gz`. Both are produced by `make review` after
`make release`. Do not send the repository history or the named PDF for
anonymous review.
The public repository is discoverable by title. Check the venue's public
artifact policy before relying on the anonymous files for double-blind review.

## Content
- [x] Abstract gives the target, population, replay result and scope of the bound
- [x] Contributions distinguish empirical rates from the finite-suite guarantee
- [x] Related work distinguishes rank-only selection from a DeltaSelect reproduction
- [ ] Authors approve the revision and any venue-specific declarations

## Experiments
- [x] Archive commit and both metadata hashes verified, both corpora rebuilt
- [x] Labels use integer counts and include three cases exactly at the margin
- [x] Prices exclude all evaluated systems; cost caps and census decisions checked
- [x] Group contrasts state assumptions; repository shuffle preserves shared systems
- [x] Power projection checked on feasible populations with different flip counts
- [x] Single-run outcomes, missingness and absence of causal identification disclosed

## Presentation
- [x] Named and anonymous builds: 10 pages, no overfull boxes or unresolved references
- [x] Generated figures, captions and table denominators checked
- [x] BibTeX checks pass without warnings

## Reproducibility
- [x] Anonymous archive contains both derived corpora, tests, analysis and generated evidence
- [x] Offline replay from derived corpus documented; raw rebuild uses pinned downloads
- [x] `07_validate.py` verifies run counts, budgets, mass conservation and costs

## Mechanics
- [x] Anonymous PDF text and XMP checked for author and repository identifiers
- [ ] Confirm venue template, page limit, appendix and artifact rules
- [ ] Check venue disclosure requirements for assisted writing and analysis
- [ ] Confirm redistribution terms for the derived data before external upload
