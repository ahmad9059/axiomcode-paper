# Response to the second external audit

The audit inspected tag `v1.0-artifact` (commit `9054153`). That tag is left in
place. The corrected study is tagged `v1.1-artifact`. Every item below was
fixed in code, the results were regenerated, and the manuscript was rewritten
from the regenerated numbers.

Numbers in this note are from the draft before the third review and are kept as
written. `audit-response-3.md` records the later corrections; in particular,
the sequential saving is 35% averaged over all comparisons but 3% on harmful
changes, and the exact false-acceptance probability of the Bonferroni
sequential audit is 0.16%, not zero.

## 2. Implementation problems

| Audit item | Fix | Check |
|---|---|---|
| 2.1 Floating-point rounding at the margin changed verdicts for three exact-margin comparisons and 1,227 point-gate verdicts | Labels and both gates now compare in integer arithmetic (`net * q + p * n <= 0` for margin `p/q`). The point gate uses the same inequality as the label; the interval gate rejects iff the upper bound is `<= -margin`. | Tests for the three real cases (50/60, 48/58, 27/37); a test that the census verdict equals the label for all 120 comparisons. |
| 2.2 Interval was not a paired Newcombe interval and under-covered (85.4% on the constructed population) | Replaced by a Wald interval centred at the sample difference with the Agresti–Min standard error (paired variance with 0.5 pseudo-counts) and a finite population correction. The paper names exactly this rule. | Reproduces the published Agresti–Min example (half-width 0.0926). Exact hypergeometric coverage on the auditor's population: 94.3%. Coverage under random sampling on the corpus: 94–97% at every budget. |
| 2.3 Policies changed algorithm between fixed, dollar, and sequential protocols; "Neyman" misnamed; $10 cap exceeded | Every policy is now an ordering; all three protocols use its prefixes. Stratified orderings interleave repositories so every prefix is proportional. "Neyman" renamed "cost-weighted" and described as a heuristic. Dollar budgets take the longest affordable prefix with no forced minimum. | Tests: fixed selection equals the ordering prefix for every policy; stratified prefixes are proportional; no dollar budget is exceeded (0 violations in 259,200 rows). |
| 2.4 Lite resolve rate divided by 500 | Resolve rate uses the split's own universe size. | Lite now has 58 named systems and 175 comparisons, as the audit computed. Test for the denominator. |
| 2.5 Transfer diagnostic shared systems across folds; "0.88 in every fold" overstated | Transfer computed between model-group-disjoint halves (groups are system-disjoint), 200 random splits plus largest-group-vs-rest. | Mean Spearman 0.52 (range 0.25–0.71); 0.50 for largest group vs rest. The paper now says sensitivity transfers only moderately. |

## 3. Conclusions

| Audit item | Resolution |
|---|---|
| 3.1 Sequential conclusion compared different policies | Each policy's Bonferroni sequential audit is compared with its own smallest fixed budget reaching the same detection. Sequential runs use the same orderings and 20 repetitions. Costs are reported over all comparisons and over harmful ones. The earlier "negative result" was wrong and is withdrawn: sequential random sampling matches a fixed 300-task audit at 34% lower cost with no false acceptances. |
| 3.2 "More data does not reduce point-gate errors" | Removed. The text now says point-gate errors near the margin fall only as the sample approaches the census (33% → 32% → 24% acceptance of 2–5 pp declines at 50/200/400 tasks under random sampling). |
| 3.3 Power numbers presented as necessary | Now called projections under uniform random sampling, a normal approximation, and observed variance. The paper states that a census reveals the effect exactly and that other designs could do better. |
| 3.4 Significance with dependent comparisons | Contrasts are tested at the model-group level with an exact sign-flip test, Holm-adjusted across 24 contrasts, with group bootstrap intervals and leave-one-group-out ranges. Result: only hardest-first (worse) survives; no ranked policy beats random sampling. |

## 4. Manuscript pipeline

| Audit item | Resolution |
|---|---|
| 4.1 Figure 4 plotted fractions on a percent axis | The frontier figure is removed; all figure writers multiply by 100 in Python and plot from CSV. |
| 4.2 H2 used the wrong policy; H3–H5 hard-coded | Verdicts are computed from the data by criteria written in `notes/pre-registration.md`; H2 uses sensitivity ranking. Current verdicts: H1 supported, H2 not supported, H3 supported, H4 supported, H5 direction only. |
| 4.3 "Pre-registered" too strong | Renamed "study hypotheses"; the plan file lists both amendments and what changed. |

## 5. Reproducibility

- Selection flow now includes every step, including the 40 systems without a
  model identifier.
- `scripts/fetch_raw.sh` checks out the archive at the recorded commit and
  downloads both task lists at pinned Hugging Face revisions with SHA-256
  checks. A corpus rebuilt from a fresh fetch is identical to the committed one.
- The corpus builder errors out if the official task list is missing.
- `requirements.lock` pins exact versions; `run_meta.json` records them; Docker
  uses the lock on Python 3.14.
- `harmful_strict` parenthesisation fixed and tested.
- `research/README.md` and `docs/methodology.md` rewritten for the current rules.

## 6. Positioning

- HarnessLens's re-scoring of two gates on 19 stored comparisons is cited; our
  distinction is the budget-dependent error analysis across nine policies
  against complete reference outcomes.
- The claim that our results explain AHE's low regression-prediction recall is
  removed.
- `P(accept | harmful)` is distinguished from `P(harmful | accept)`.

## What changed in the findings

| Claim in v1.0 | v1.1 |
|---|---|
| Best policy detects 36% at 50 tasks; selection beats random | Random 20%, best 30%; no ranked policy beats random at the group level after correction |
| Interval gate holds, point gate accepts about half of sub-margin declines | Point gate rejects 47% of tolerated declines and accepts 19% of harmful ones at 50 tasks; interval gate accepts at most 1% |
| Early stopping is a negative result | Corrected sequential random sampling saves 34% of a fixed audit's cost at equal detection |
| Sensitivity transfers with rho = 0.88 | Group-disjoint rho = 0.52 |
| (new) | Ranked policies inflate the estimated decline 1.5–1.9× and their intervals cover the suite effect 52–86% of the time |
