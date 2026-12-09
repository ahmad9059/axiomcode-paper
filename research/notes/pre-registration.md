# Pre-registration

Fixed before the first run of the grid, 2026-12-10. Recorded here so the
analysis plan cannot be adjusted after seeing results. Revised once, before the
final analysis, to address an external audit: labels became effect-based,
statistics became system-disjoint, the gate gained a finite-population
correction, and the aggregation moved from majority voting to per-audit
probabilities.

## Question

At the same evaluation budget, which task-selection policy best detects harmful
coding-harness changes while still accepting useful ones?

## Corpus

Same-model pairs of archived SWE-bench Verified submissions, ordered by
submission date. Harmful: full-suite effect at most -2 pp. Useful: at least
+2 pp. Everything else neutral. No cherry-picking of pairs after the run.

## Policies

Random, stratified by repository, cheapest-first, priciest-first,
hardest-first, sensitivity-ranked, DeltaSelect-style correlation, stratified
plus sensitivity, and cost-aware Neyman allocation. All task statistics come
from comparisons sharing no system with the one being judged.

## Budgets

5, 10, 25, 50, 100, 200, 300, 400 paired rollouts; $10 to $400 in matched
spend. Sequential audits capped at 400 tasks, batch of five.

## Gates

Point-estimate gate and Newcombe score-interval gate, both at margin 2 pp, with
the interval scaled by the finite population correction.

## Hypotheses

- H1 detection rises with budget
- H2 sensitivity selection beats random at matched budget
- H3 point gate accepts more sub-margin declines than interval gate
- H4 declines beyond the margin need most of the suite
- H5 cheapest-first is worse than random under matched rollouts

## Analysis

Primary outcomes: detection, false acceptance, false rejection, hold rate,
realised cost. Intervals bootstrap over comparisons; policy comparisons use
Wilcoxon signed-rank on per-update detection probabilities; effect-size strata
reported separately; margin sweep as a robustness check; Lite split used as a
replication, not pooled.

## Decision rule for the paper's claim

The paper reports a floor when establishing a decline one point beyond the
margin requires almost the whole 500-task suite. No alternative threshold is
substituted after the fact.
