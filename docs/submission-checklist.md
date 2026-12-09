# Submission checklist

Tick every item before sending the PDF to a venue.

## Content
- [ ] Title, subtitle, and author block are final (un-anonymise if camera-ready)
- [ ] Abstract states problem, approach, and a *number*
- [ ] Every `\todo{}` is resolved (`make lint`)
- [ ] Contributions are explicit and match what the paper delivers
- [ ] Related work cites the closest 3–5 papers and explains the difference
- [ ] All claims of novelty are defensible

## Experiments
- [ ] Benchmark versions and sizes are stated
- [ ] Baseline configurations are stated (model, temperature, turns)
- [ ] Number of runs and variance are reported
- [ ] Statistical tests are reported where claims are comparative
- [ ] Ablations cover each proposed component

## Presentation
- [ ] No overfull hboxes > 5pt (`grep Overfull build/main.log`)
- [ ] All figures are vector, legible at 100%, and have descriptive captions
- [ ] All tables use `booktabs`, no vertical rules, units in the caption
- [ ] `\cref` used throughout; no hard-coded "Figure 3"
- [ ] Spell-checked (`cspell` or the VS Code Code Spell Checker)

## Reproducibility
- [ ] Harness, prompts, and evaluation scripts are released
- [ ] README documents how to reproduce every table
- [ ] Artifact/replication appendix (if the venue has an artifact track)

## Mechanics
- [ ] `make release` builds cleanly from a fresh clone
- [ ] Page limit respected (check the venue's rules)
- [ ] Anonymity rules respected (no self-identifying URLs)
- [ ] Bibliography entries are complete and correct
- [ ] PDF metadata (title/author) is set via `\hypersetup`
