# Review follow-up: v1.3

The review and revision process included AI assistance. These checks are
part of manuscript development, not a claim of independent peer review.

## Which decision is protected?

The paper now leads with the fixed-suite guarantee. The eight-look Wald
comparator detects slightly more harmful changes and stops sooner on average.
The guarantee, not empirical dominance, motivates the boundary rule.
Completing the census on holds resolves them by construction; that detection
rate is no longer a headline result.

The iid calculation changes both sampling and calibration. It models
independent paired draws from a stable law. Its scenarios do not supply
fresh executions, and even evaluating 500 draws would not be a census.

## Checks against the review

- Recomputed all 500 median task prices from 29 loaded, non-target cost
  reporters. One additional directory with costs had zero resolved tasks
  and failed the archive loading criterion. The paired total is $232.87.
- Matched 80 non-random policy-table cells against individual audit records.
  Checked development-pool sizes against the two exclusion rules. The
  earlier-only and model-disjoint DeltaSelect-style rates are 30.5% and
  31.82%. Its 200-task group contrast is descriptive after correction.
- Reversing six tied dates gives 28 harmful cases and 65.63% detection.
  Only 12 original pairs have matching agent tags; one is harmful.
- Recounted Wald paths using integer prefix counts and the number of
  possible suffixes after first acceptance. At 20% flips (45 gains and
  55 losses) the result is 1.9910%, slightly below the review's 2.01%.
- Checked all 80 single-look detection probabilities by summing integer
  hypergeometric weights. Maximum absolute difference from the log-weight
  computation was below 2e-13. The first match is 345, not the 340-task
  fixed Wald comparator.
- Summed the conditional iid tails for all 1,808 look/component-count
  combinations. Maxima were 0.003114 and 0.003097 (rounded), both below
  0.025/8. The test suite includes smaller exact checks and a hand-computed
  stopping example.
