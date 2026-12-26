# Study plan and amendment history

This file records which parts of the analysis were fixed before results were
seen and which were changed afterwards. The paper calls H1 to H5 "study
hypotheses", not preregistered hypotheses, because this record lives in the same
repository as the analysis and does not independently prove when it was
written. The git history is the timeline.

## Original plan (committed together with the first results in c8eb7bf, 2026-12-10)

The plan below was written while the study was designed, but it entered the
repository in the same commit as the first results, so the history cannot show
that it came first.

Question: at the same evaluation budget, which task-selection policy best
detects harmful coding-harness changes while still accepting useful ones?

Corpus: same-model pairs of archived SWE-bench Verified submissions, ordered by
submission date. Lite used as a replication, not pooled.

Policies: random, stratified by repository, cheapest-first, priciest-first,
hardest-first, sensitivity-ranked, DeltaSelect-style correlation, stratified
plus sensitivity, and a cost-weighted policy.

Budgets: 5 to 400 paired rollouts; $10 to $400; sequential audits up to 400
tasks in batches of five.

Gates: point estimate and an interval gate at a 2 pp margin.

Hypotheses:

- H1 detection rises with budget
- H2 sensitivity-based selection beats random at matched budget
- H3 the point gate accepts more harmful changes than the interval gate
- H4 declines just beyond the margin need most of the suite
- H5 cheapest-first is worse than random sampling

Review notes document feedback during drafting and AI-assisted revision.
They do not establish independent human peer review.

## Amendment 1 (after the first review, commit 1f91f17)

- Harm label changed from "effect at least 2 pp and bootstrap interval
  excludes zero" to effect-based only. Reason: the filter removed small
  regressions. The strict population is kept as a robustness check.
- Task statistics changed from pair-level folds to system-disjoint
  development sets.
- Aggregation changed from a majority over repetitions to per-audit
  probabilities.
- H3 reworded from "sub-margin declines" to "harmful changes".

## Amendment 2 (after the second review; released with Amendment 3 as v1.1-artifact)

- Interval replaced: the earlier implementation combined two Wilson intervals as
  if gains and losses were independent and under-covered (85% on a constructed
  population). Now: Agresti–Min standard error with a finite population
  correction, centred at the sample difference; coverage is reported.
- Exact integer arithmetic for labels and gate comparisons, fixing three
  boundary comparisons that floating-point arithmetic classified differently.
- Policies redefined as orderings so that fixed, dollar, and sequential budgets
  evaluate the same algorithm; dollar caps are never exceeded; the
  cost-weighted policy is no longer called Neyman allocation.
- Lite resolve rate computed against 300 tasks instead of 500.
- Transfer check moved to model-group-disjoint halves.
- Policy contrasts moved from comparison-level tests to group-level sign-flip
  tests with Holm correction across 24 contrasts.
- Sequential audits repeated 20 times and compared with each policy's own fixed
  budget.
- Hypothesis verdicts computed from the data by the criteria below.

## Amendment 3 (after the third review)

- Random sampling is computed exactly instead of averaged over 20 repetitions:
  multivariate hypergeometric sums at fixed budgets, and a forward recursion
  over (gains, losses) for sequential audits. This moved several rates by one to
  three points and showed that the Bonferroni sequential audit accepts 0.16% of
  harmful changes, not zero as the 440 simulated audits suggested.
- Sequential savings are reported over all comparisons and over harmful ones
  (35% and 3% against a fixed audit with the same detection); the matched fixed
  budget for random sampling is read from the exact curve on a 5-task grid.
- Direction for H2 and H5 is read from the group-level difference, the
  statistic that is tested, instead of pooled means. No verdict changed.
- Added after the results, and labelled so in the paper: a schedule looking
  every 50 tasks (Bonferroni over 8 looks); the interval without the
  finite-population correction; detection contrasts over the 8 groups with
  harmful comparisons (descriptive, since with 8 groups no contrast can reach
  Holm-adjusted p < 0.05 across 24 contrasts); a shuffled null for
  repository-level declines.
- H2 stays on correct verdicts. Judging it on detection was considered and
  rejected: with 8 groups the smallest attainable adjusted p is 0.19, so the
  verdict would be fixed before seeing the data.

## Verdict criteria (Amendments 2 and 3)

- H1: supported if every policy's detection is non-decreasing in budget.
- H2: supported if sensitivity ranking beats random sampling on correct verdicts
  with Holm-adjusted p < 0.05 at any of 50, 100, 200 tasks; "not established"
  if the group-level difference has the same sign at all three budgets but no
  test survives; otherwise not supported.
- H3: supported if, under random sampling, the point gate's false acceptance
  exceeds the interval gate's at every budget from 25 to 200 tasks.
- H4: supported if the projected median sample for a 3 pp decline exceeds half
  the suite.
- H5: as H2, for cheapest-first worse than random; "direction only" if the
  group-level difference is negative at all three budgets but not significant.

## Amendment 4 (post hoc, v1.2)

The five verdict criteria above were retained. The added analyses are
exploratory, not preregistered.

- Exclude every evaluated system from the common price pool. Recompute the
  cost-dependent orderings, dollar caps and costs on both splits.
- Replace independent repository shuffles with 10,000 joint row permutations
  and a plus-one p-value. The result moves from 0.014 to 0.058.
- Check strictly earlier development comparisons and unseen model strings
  at 50 tasks with 100 tie-breaking seeds; also omit the largest group from
  scoring, separate exact-margin cases and exclude tied dates.
- Stress-test Wald thresholds with ten losses and no gains. Add the exact
  boundary gate, two fixed-look comparators and census completion of holds.
  The score, grid and example were chosen after examining the original data.
- Evaluate the projection at its rounded median budget for feasible 3, 5,
  10 and 15 pp declines with no gains, about 20% flips or about 40% flips.
- Preserve per-pair sequential probabilities and distinguish decisions at
  the final look from early stops. Remove obsolete legacy summary files.

## Amendment 5 (post hoc, v1.3)

After review we made the scheduled boundary gate the primary presentation.
The original exploratory hypotheses are unchanged. We selected five flip
rates at net -10, reversed all tied dates, decomposed completion costs by
class and matched detection retrospectively on an 80-point single-look
boundary grid. We added a separate iid multinomial gate and scenarios with
the archived frequencies as inputs. These are model calculations, not new
executions or validation against a deployment population.

## Amendment 6 (reporting only, v1.4)

Moved date reversal into the primary results, reported the fraction of
harmful comparisons undetected at the cap and the matched saving on that
class, and described independent draws as a sensitivity analysis. Added
an offline price cross-check. No labels, schedules or estimates changed.

## Amendment 7 (post hoc, v1.5)

AI-assisted review raised the question of whether the score or the calibration
accounted for observed differences. We compared the existing score with the
paired Wald ordering at identical strict tail allocations and scheduled looks.
The comparator and sparse-prefix illustration are exploratory. We kept the
original hypotheses and underlying calculations. Table 7 now describes H4
as a projection, not observed power. The policy ID `delta_corr` still denotes
the same absolute-correlation proxy, distinct from published DeltaSelect.

## Amendment 8 (post hoc, v1.6)

An AI-assisted pre-submission review asked whether the union bound over eight
looks wastes error budget and how the gate compares with an anytime-valid test.
We added (a) the exact probability of ever crossing each boundary for all 246
suites per side, (b) schedule-wide tails, raised separately for each side and
ordering until that probability reaches 2.5%, and (c) three betting tests for
sampling without replacement at the same limit.

This corrected an earlier reading. In v1.5 the exactly calibrated Wald rule
deferred 84% of neutral pairs against 57% for the score R. Most of that gap
came from the common 1/320 tail, which left Wald's acceptance budget unspent.
At equal error the figures are 59% and 52%, and both rules average 192 tasks.
The paper now credits the calibration rather than the score.

The boundary gate keeps its 1/320 tails and all earlier estimates are
unchanged. The betting rule quoted in the paper is the one of the three with
the highest detection on these pairs, which favours it. The power figure and
the margin and dollar-budget tables were dropped because the text gives their
main values; the data files remain in the artifact.
