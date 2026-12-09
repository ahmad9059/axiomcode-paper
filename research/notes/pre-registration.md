# Pre-registration

Fixed before the first run of the grid, 2026-12-10. Recorded here so the
analysis plan cannot be adjusted after seeing results.

## Question

At the same evaluation budget, which task-selection policy best detects harmful
coding-harness updates while still accepting useful ones?

## Corpus

Same-model pairs of archived SWE-bench Verified submissions, ordered by
submission date. Harmful: full-suite effect at most -2 pp and bootstrap
interval excluding zero. Useful: at least +2 pp and interval excluding zero.
Everything else neutral. No cherry-picking of pairs after the run.

## Policies

Random, stratified by repository, cheapest-first, priciest-first,
hardest-first, sensitivity-ranked, DeltaSelect-style correlation, stratified
plus sensitivity, and cost-aware Neyman allocation. All task statistics from
development folds only.

## Budgets

5, 10, 25, 50, 100, 200, 300, 400 paired rollouts; $10 to $400 in matched
spend. Sequential audits capped at 400 tasks, batch of five.

## Gates

Point-estimate gate and Newcombe score-interval gate, both at margin 2 pp.

## Hypotheses

- H1 detection rises with budget
- H2 sensitivity-based selection beats random at matched budget
- H3 point gate falsely accepts more often than interval gate
- H4 regressions of 2-5 pp are not detectable on this suite
- H5 cheapest-first is worse than random

## Analysis

Primary outcomes: detection, false acceptance, false rejection, inconclusive
rate, realised cost. Intervals bootstrap over updates; paired comparisons use
exact McNemar. Effect-size strata reported separately. Lite split used as a
replication, not pooled.

## Decision rule for the paper's claim

The paper reports a floor when the required sample size for a 2 pp effect
exceeds 500 tasks for the median update. No alternative threshold is
substituted after the fact.
