# Response to the external audit

This note answers the first external review, whose points are quoted or
summarised below. It records what changed and where to check it. Section
numbers refer to the manuscript at the time of the response.

## Definite contradictions

| Audit point | Resolution |
|---|---|
| 1.1 169 systems / 19 groups cannot yield 120 pairs | Correct: the text conflated all systems with pairable ones. The selection flow is now stated: 169 parsed, 165 in the resolve-rate window, 84 model strings, 19 strings with at least two systems covering 60 systems, and C(n,2) summed to 120. Provenance records the flow. |
| 1.2 McNemar counts inconsistent with Table 2 | Correct: the old test aggregated twice and described an ensemble. Replaced by Wilcoxon signed-rank on per-update detection probabilities computed from the same decisions as the table. Reported counts now match (e.g. 8 vs 3 at fifty tasks, p=0.62; 68% vs 42% at 200, p=0.013). |
| 1.3 Table 3 reports bands with no harmful cases | Correct: the bands were computed over all negative-effect comparisons and the caption called them harmful. Bands are now margin-relative (inside, 2-5, 5-10, >10 pp), counts are shown, and the text separates tolerated declines from harmful ones. |
| 1.4 Lite 12 discordant vs 10 harmful | Correct: the test pooled all comparisons. The Lite corpus now has 33 harmful comparisons under the effect-based label, and the paired test is restricted to harmful ones (14 vs 14, p=0.062). |
| 1.5 69% vs 77%, "only configuration", 48% denominator, cheapest under dollars | All corrected. Best at 100 tasks is 50%; no claim of uniqueness; the masked share is reported as 58 of 120; cheapest-first is described as worst under matched rollouts and competitive under dollars only because it buys more tasks. |

## Statistical target

- The target is now stated as the finite suite mean, and the interval carries a
  finite population correction. The power analysis targets the gate boundary
  (distance from the margin), not zero. A three-point decline needs 484 of 500
  tasks; a decline at the margin is unresolvable.
- The "half at every budget" argument was wrong for all sub-margin declines.
  The text now says the point gate rejects about half of tolerated declines
  (false alarms) and accepts 45% of declines just beyond the margin at fifty
  tasks, a rate that does not fall with budget because the effect is near the
  boundary.

## Protocol

- 3.1 selected subsets: the gate is now described as a decision heuristic whose
  error rates are measured, not as a nominal-coverage interval.
- 3.2 majority voting: removed. The reported quantity is the probability that a
  single audit reaches a verdict, averaged over repetitions.
- 3.3 pair-level leakage: replaced by system-disjoint development sets. For a
  pair (A,B) no comparison touching A or B enters the task statistics.
- 3.4 sequential stopping: reported twice. The nominal rule detects 86% at 86
  tasks; a Bonferroni threshold for eighty looks detects 59% at 185 tasks,
  which is no better than a fixed 200-task audit. The paper now treats early
  stopping as a negative result.

## Corpus and evidence

- 4.1 historical comparisons, not maintenance edits: stated in the abstract,
  corpus, scope, and threats.
- 4.2 completeness: acknowledged as unverifiable from the archive, with the
  partial-evaluation example.
- 4.3 significance filter: removed; labels are effect-based, and the strict
  population is a robustness check.
- 4.4 13 cases: the effect-based label gives 22 harmful comparisons; exact
  intervals are reported and no claim of near-certain detection is made.
- 4.5 dollars: described as a common reference-price scenario; cost is not
  reconstructed per comparison.
- 4.6 limitations-as-guarantees: softened to "not identified by this design".

## Novelty and references

- Closest prior work is described more precisely (HarnessLens, Beyond Prompts,
  DeltaSelect as re-implementation), and Stop Guessing (ACL Findings 2026) is
  cited for sequential evaluation.
- Newcombe's paired-data paper is now cited (17(22):2635-2650, not the
  independent-proportions paper).
- OpenHands authors corrected; Beyond Prompts cited as Findings of EMNLP 2026;
  observation-masking cost denominator fixed.

## Reproducibility

- Artifact URL and tag are in the appendix. The pipeline regenerates every
  table, figure, and macro from the committed corpus. Docker runs the whole
  analysis without model access.

## What remains open

- A corpus of fine-grained edits to one harness is still needed to study the
  one- and two-point regime directly.
- Repeated executions would allow separating execution noise from task noise;
  the archive has one run per system per task.
- Probability sampling would be required to claim coverage for a selected
  subset; the current gate is evaluated empirically instead.
