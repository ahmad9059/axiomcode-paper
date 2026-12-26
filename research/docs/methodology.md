# Methodology notes

## Why replay

The question is about the decision: given the outcomes an audit would observe,
does it reach the right verdict? Replay isolates that question. Every policy sees
the same comparisons and the same recorded outcomes, so a difference between
policies cannot come from the comparison, the model, the container, or the day.
The cost is that run-to-run variance is absent and its effect is not identified.

## Information boundary

For a comparison `(A, B)`, task statistics come from comparisons that involve
neither `A` nor `B`. Pair-level folds are not enough: `(A, C)` and `(C, B)`
satisfy `d_AB = d_AC + d_CB` task by task.

## Labels and boundary

- harmful: `net / N <= -margin`; useful: `net / N >= margin`; neutral otherwise
- computed with integers, so the three comparisons that decline by exactly 10 of
  500 tasks are harmful everywhere
- no significance filter; the strict population (bootstrap interval excludes
  zero) is a robustness check

## Gates

- point gate: reject iff `net / n <= -margin` (same inequality as the label)
- interval gate: reject iff upper bound `<= -margin`; accept iff lower bound
  `> -margin`; hold otherwise
- the interval is centred at `net / n`, with the Agresti–Min "Wald+2" standard
  error (0.5 added to each discordant cell, `n* = n + 2`) and the finite
  population correction `sqrt((N - n) / (N - 1))`
- at a census the half-width is zero and the verdict equals the label; a unit
  test checks this for all 120 comparisons
- coverage is checked, not assumed: about 95% under random and stratified
  sampling at every budget; 52–86% for ranked orderings at 50–200 tasks

## Policies and protocols

Each policy is an ordering. Fixed budgets take the first `k` tasks, dollar
budgets the longest prefix whose paired cost fits under the cap, sequential
audits walk the ordering in batches of five up to 400 tasks. Stratified
orderings interleave repositories so every prefix is approximately proportional. The
cost-weighted ordering sorts by `U / w` with `w = (sensitivity + 0.02) /
sqrt(cost)`; it is a heuristic, not Neyman allocation.

## Aggregation

The reported quantity is the probability that one audit reaches a verdict.

- Random sampling is exact. At a fixed budget `k`, the sampled numbers of gains
  and losses are multivariate hypergeometric, and verdict probabilities and
  coverage are sums over that distribution (`analysis.exact_random`).
- Sequential random audits are exact too. The stopping rule depends only on the
  gains and losses seen so far, so a forward recursion over those counts, one
  draw at a time, gives each verdict's probability and the expected tasks and
  cost (`analysis.exact_random_sequential`). Expected cost uses the mean cost of
  each outcome class, which is exact because draws are exchangeable within a
  class. Tests check both calculations against each other and against
  simulation.
- Every other policy, and every dollar budget, is repeated 20 times per
  comparison and averaged.

## Sequential audits

The planned schedule looks every five tasks up to 400, with a nominal threshold
(`z = 1.96`) and a Bonferroni threshold over 80 looks (`z = 3.42`). A post-hoc
schedule looks every 50 tasks with a Bonferroni threshold over 8 looks
(`z = 2.73`). These normal thresholds do not guarantee tail control: at ten
losses and zero gains, false acceptance reaches 5.87% and 8.46%, respectively.
Sequential and fixed audits use the same orderings.

The post hoc boundary gate uses a monotone signed score. For a uniform prefix,
`boundary.critical_values` counts subsets exactly at net -10 (upper tail) and
-9 (lower tail), retaining all feasible discordance totals. Each strict tail
gets 0.025 divided by the number of looks. For 500 tasks this is 246 populations
per direction. Tests independently sum all 3,936 look/population tails for
the eight-look design and check each feasible single-step score increase.
The wrong-decision bound is for the fixed population, not future runs.
`completion_cost` charges a full suite on holds and actual cost on early
decisions. Completing holds does not reverse early errors.

The eight-look boundary gate averages 292.30 tasks on harmful comparisons.
The first matching fixed boundary budget on the five-task grid is 345,
a saving of 15.28% before completion. The 80-look Wald design has a
different fixed Wald comparator and saves about 3% on harmful comparisons.

For Verified, exclude every reporter used as either side of a comparison
before taking task medians (39 loaded price reporters minus 10 targets).
The full price is twice the sum of the 500 medians. Uniform sampling of
345 tasks costs 345/500 of that in expectation. For class means with
completion, average `completion_cost` for `threshold=boundary` in
`exact_sequential.csv`, grouping by the integer net from `pairs.csv`.
This accounts for the prices of actual outcomes along stopping paths.

## Inference

Comparisons cluster into 19 model groups (8 contain harmful comparisons). Policy
contrasts use the per-comparison probability of a correct verdict, averaged
within each group so that a group counts once, tested with an exact sign-flip
test and Holm-adjusted across 24 contrasts. Bootstrap intervals over groups and
leave-one-group-out ranges are reported with each contrast.

Detection contrasts over the 8 groups with harmful comparisons are reported as
description. With 8 groups the smallest two-sided sign-flip p is 2/256, and
Holm across 24 contrasts multiplies it to 0.19, so none can reach 0.05.

## Finite-population correction

The correction targets the recorded suite mean, which is what the replay
scores. A live audit observes fresh, random outcomes, and a census does not
remove run-to-run noise. Omitting the correction is a width sensitivity
check (`facts.json` key `nofpc`), not an identified execution-noise model.

## Repository-level declines

For comparisons with a non-negative suite effect, the count with some
repository (at least 10 tasks) declining by more than the margin is compared
with a null that shuffles rows jointly across all systems, preserving
repository sizes and shared outcomes (`analysis.masking_null`, 10,000 draws).
The upper-tail Monte Carlo p-value is (1 + exceedances including ties) / 10,001.

## Projection

The required sample for the interval gate is projected under uniform random
sampling without replacement, a normal approximation, and each comparison's
observed per-task variance, as a function of the distance between the true
decline and the margin. It is a projection for that design, not a lower bound.

## Transfer check

Per-task sensitivity is compared between halves of the corpus split by model
group. Groups are system-disjoint, so no system appears on both sides.

## Post-review gate comparisons

`08_gate.py` calibrates 80 separate one-look rules (5 through 400 by 5)
with 2.5% per tail and compares mean rejection on the 22 harmful cases
to the eight-look boundary rule. `gate.json` → `fixed` is this match.
`facts.json` → `seq_matched_random_exact` always uses a fixed **Wald**
comparator, even for a sequential boundary row. Each hold at the 400-task
cap costs 100 additional tasks under completion. The date check exchanges
candidate and baseline for every tied date, recomputing paths and labels.
The flip curve holds losses minus gains at ten and varies their sum.

`09_iid.py` uses the eight scheduled looks but samples independently with
replacement. At mean -0.02 the gain/loss/tie law is a mixture of
(0,.02,.98) and (.49,.51,0). Conditional on the number of draws from
the second component, the two binomial counts have integer joint weights
with denominator 100^k. Both tails must pass for every possible component
count, so mixing cannot violate the bound. The recursion propagates surviving
mass using the same probabilities at every draw. Frequencies in `iid_pairs.csv`
describe scenarios based on recorded pairs, not estimates of live error rates.

## Score comparison with fixed calibration

`10_calibration.py` applies the same uniform permutations in distribution,
eight looks and 1/320 per-look tail limit to two orderings. `boundary` uses
the integer discordance score R. `exact_wald` orders by the paired Wald
statistic, replacing the normal critical values with calibrated cutoffs.
At each look the finite-population correction is a positive constant.
Sort the distinct rational values of
`a*abs(a) / ((k+2)*(g+l+1) - (g-l)^2)`, where `a=50*(g-l)+k`.
Include zero and number ranks consecutively, with zero assigned rank zero.
This preserves Wald ordering exactly, including ties. For the upper tail
change losses to ties until net -10. For the lower tail change gains to
ties until net -9 or gains run out, then ties to losses as needed. On
the negative tail decreasing gains can only decrease the statistic.

`calibration_tails.csv` gives the cutoff and a worst-case composition
(gains and losses in the full suite) for each ordering, look and direction.
The reported fraction is a fixed-look strict tail ignoring earlier stops.
Its numerator times 320 must not exceed its denominator. If several
compositions attain the maximum the file gives the one with fewest gains.
`calibration_pairs.csv` gives stopping probabilities and expected tasks and
reference costs with and without completion. `calibration.json` averages
them within class. The full-suite fallback leaves the early errors intact.
These are not repeated live executions.

Group bootstrap intervals in the ranking analysis resample already computed
model-group contrasts. They condition on rankings and replay seeds. The
`delta_corr` identifier means absolute task/score correlation, not the
fifth percentile of signed correlations over resampled trials.

## Same limit, other rules

`11_alternatives.py` uses `boundary.crossing`, a forward recursion that keeps
only paths which have not yet crossed one boundary. Ignoring stops on the
other side can only raise the result, so it bounds the wrong-verdict
probability. Raising outcomes under a common permutation raises the score at
every look, so the event "ever crosses" is also largest at net -10 (accept) or
-9 (reject). For each ordering and side, a
bisection over integer denominators finds the largest per-look tail whose worst
crossing probability stays below 2.5%: 1/186 (accept) and 1/199 (reject) for
the score R, 1/87 and 1/199 for the Wald ordering. At the common 1/320 tail the
worst crossing probabilities are 1.58% and 1.62% for R but 0.63% and 1.62% for
Wald, so equal tails do not compare the orderings at equal error. The recursion
is floating point; the search keeps a margin of 1e-9.

The betting tests follow Waudby-Smith and Ramdas (2024, section 5) with
outcomes rescaled to [0, 1], truncation 3/4 and one capital process per error,
each stopped at 40. `agrapa`, `plugin` and `horizon` are the approximate GRAPA
bet, the predictable plug-in bet and the plug-in bet for a fixed horizon of
400. Each pair uses 4,000 shuffles. `batch_tasks` rounds the stopping time up
to a multiple of 50: a finished batch is replayed in shuffled order, which
leaves the verdicts unchanged. Tests check the wrong-verdict rate on
boundary suites and compare `crossing` with full enumeration on a small suite.
