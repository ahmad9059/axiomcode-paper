# Methodology notes

## Why replay

The question is about the *decision*, not about the agent: given the outcomes a
policy would observe, does it reach the right verdict? Replay isolates that
question. Every policy sees the same updates and the same task outcomes, so a
difference between policies cannot come from the update, the model, the
container, or the day.

The cost is that run-to-run variance is absent. The direction of the bias is
known: live execution adds noise, which makes every detection rate an upper
bound and every required sample size a lower bound.

## Fold discipline

Updates are split into five folds stratified by the sign of the true effect.
For an update in fold *f*, every task statistic a policy uses (difficulty,
sensitivity, task/score correlation) is computed from the updates in the other
four folds. The policy then chooses tasks and sees only those outcomes. This is
the replay analogue of a deployed gate that has seen previous changes but not
the current one.

## Labels

An update is harmful when the full-suite effect is at most minus the margin
*and* a paired bootstrap interval over tasks excludes zero. The double
condition prevents a noisy half-point difference from becoming ground truth.
Neutral updates are those whose interval contains the margin band.

## Gates

`point` accepts unless the observed difference is below minus the margin.
`ci` uses Newcombe's hybrid score interval for a paired difference of
proportions: reject if the upper bound is below minus the margin, accept if the
lower bound is above it, inconclusive otherwise.

The score interval matters. A normal interval collapses to zero width when a
small sample happens to contain only tasks that both harnesses resolve, which
would make a naive gate accept a harmful update with full confidence. The score
interval stays wide, and a correct gate reports inconclusive.

## Cost model

`per_instance_details.json` gives the dollar cost of individual runs. The
median across cost-reporting runs is used as the per-task price. A paired
audit costs twice the sum of selected task prices, since base and candidate
both have to run.

## Statistics

- Bootstrap over updates (not over tasks) for detection and false-rejection
  intervals, because the update is the independent case.
- Exact McNemar on discordant pairs for policy comparisons.
- Required sample size from each update's observed per-task variance
  (`required_n`), reported as a median over updates.

## Known choices

- Resolve-rate window 15 to 95 percent, to drop truncated runs and broken
  parsers.
- Repositories with fewer than ten tasks are excluded from the masking
  analysis, because a single flipped task moves a small group by ten points.
- The Lite replication inherits Verified task costs by instance id and imputes
  the Verified median otherwise; cost-based policies are reported on Verified
  only.
