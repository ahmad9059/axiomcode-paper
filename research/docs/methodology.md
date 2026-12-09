# Methodology notes

## Why replay

The question is about the *decision*: given outcomes a policy would observe,
does it reach the right verdict? Replay isolates that question. Every policy
sees the same comparisons and the same task outcomes, so a difference between
policies cannot come from the comparison, the model, the container, or the day.

The cost is that run-to-run variance is absent. The direction of that bias is
not identified: live execution adds noise, which changes both the detection
rates and the required samples in ways this design cannot estimate.

## Information boundary

For each comparison, task statistics are computed from comparisons that share
no system with it. Splitting pairs into folds is not sufficient: a held-out
pair $(A,B)$ can share a system with training pairs $(A,C)$ and $(C,B)$, and
then $d_{AB}=d_{AC}+d_{CB}$, so the held-out difference is reconstructible.
Excluding both endpoints removes that route.

## Labels

A comparison is harmful when the recorded effect is at most minus the margin,
and useful when it is at least plus the margin. The label is effect-based and
does not require an interval to exclude zero. A significance filter would
remove small regressions, which are the cases a cheap audit is most likely to
miss. The strict population (interval excluding zero) is kept as a robustness
check.

## Gates

`point` accepts unless the observed difference is below minus the margin.
`ci` uses Newcombe's hybrid score interval for a paired difference of
proportions, scaled by $\sqrt{1-k/N}$ for sampling without replacement from the
finite suite: reject if the upper bound is below minus the margin, accept if
the lower bound is above it, hold otherwise.

The interval does not carry nominal coverage when tasks are selected by
sensitivity or price, because the selected subset is not a probability sample.
The gate is therefore a decision heuristic, and its error rates are measured
against the full-suite effect.

## Aggregation

A stochastic policy is repeated twenty times per comparison and budget. The
reported quantity is the probability that a *single* audit reaches a verdict,
estimated as the mean over repetitions. We do not take a majority across
repetitions: that would describe a twenty-audit ensemble with twenty times the
cost.

## Power

The gate rejects only when the interval is below the margin, so the relevant
separation is the distance between the true decline and the margin. Required
sample size uses the finite population correction and is solved for the
distance, not for the effect from zero. A decline exactly at the margin has
zero separation and cannot be resolved by any sample.

## Statistics

- Bootstrap over comparisons for detection intervals.
- Cluster bootstrap over model groups for dependence.
- Wilcoxon signed-rank on per-update detection probabilities for policy
  comparisons.
- Margin sweep from one to five points.

## Known choices

- Resolve-rate window 15 to 95 percent, to drop truncated runs and broken
  parsers.
- Repositories with fewer than ten tasks are excluded from the masking
  analysis.
- The Lite replication inherits Verified task costs by instance id; cost-based
  policies are reported on Verified only.
