# Response to the third external review

The review read the v1.1 draft. Each point was checked against the code and
data before acting. Points that held were fixed in code, the results were
regenerated with `make study`, and the manuscript was updated from the new
macros. Appendix A.2 of the paper lists every methodological change since the
first version.

## Points that held

| Review point | Resolution |
|---|---|
| The `v1.1-artifact` tag cited in the paper does not exist | Created with this revision. `v1.0-artifact` is unchanged. |
| `make test` fails when `PY` is a relative path | The Makefile resolves `PY` to an absolute path; `make test PY=.venv/bin/python` passes (32 tests). |
| The sequential saving (34%) is averaged over all comparisons; on harmful changes it is about 2% | Confirmed. Costs are now reported both ways in the abstract, introduction, results, discussion, and conclusion. With exact probabilities: 35% over all comparisons and 3% on harmful changes against a fixed audit with the same detection (305 tasks). The saving comes from accepting non-harmful changes early. |
| Random-sampling rates carry Monte Carlo noise, notably in the 6-comparison inside-margin band | Random sampling is now computed exactly: multivariate hypergeometric sums at fixed budgets and a forward recursion over (gains, losses) for sequential audits. Two tests check the calculations against each other and against simulation. Rates moved by one to three points (for example 20% to 19% at 50 tasks, 48% to 45% at 200), and the Bonferroni sequential audit's false acceptance is 0.16%, not the zero seen in 440 simulated audits. The abstract now quotes point-gate false alarms over all 17 neutral comparisons rather than the 6-comparison band. |
| "What the aggregate hides" may be chance | A shuffled null (task differences permuted across repositories within each comparison, 2000 draws) expects 49 flagged comparisons (95% range 42 to 56) against 58 observed, p = 0.014. In 36 of the 58 the worst repository's net loss is one or two tasks (the review counted 45 under a looser definition). The section was folded into the robustness results and now says that most apparent repository-level declines cannot be told apart from noise. |
| Missing related work: Ayyad et al. (arXiv 2609.24928), Asgari et al. (2611.34617), Ariño de la Rubia and Pafka (2609.33812) | All three verified on arXiv and added. The paper now separates their goal (estimating a score, finding failures) from ours (accept/reject/hold decisions, calibration). |
| The finite-population correction treats one-run outcomes as fixed truth | Stated in design and threats. A live audit should drop the correction; detection without it is reported (18%, 35%, 48% at 50, 200, 400 tasks against 19%, 45%, 66%). The threats section also notes that the reference labels are single runs. |
| Why would a team not simply pay $268 for a census? | The introduction now gives the reasons: wall-clock time per decision, the rate of harness changes, and the fact that cached baselines halve the cost but not the candidate's rollouts. |
| A coarser look schedule might do better | Added and labelled post hoc: looking every 50 tasks with Bonferroni over 8 looks (z = 2.73) rejects 61% of harmful changes, accepts 0.5%, and uses 192 tasks on average, close to the review's figures (61%, 192 tasks, $103, 0.4%). Against a fixed audit with the same detection (350 tasks) it saves 45% overall and 19% on harmful changes. |
| H2 is judged on correct verdicts, which mostly reflect useful changes; 11 of 19 groups have no harmful comparison | Detection contrasts over the 8 groups with harmful comparisons are now in Table 4 next to the correct-verdict contrasts. They are descriptive: with 8 groups the smallest attainable two-sided p is 2/256, and Holm over 24 contrasts lifts it to 0.19. H2 keeps its stated criterion; switching it to detection would fix the verdict before seeing the data. |
| The paper says the hypotheses were written before the first analysis run | Corrected in the paper and in `notes/pre-registration.md`: the plan was committed together with the first results (c8eb7bf). |
| Method changes are not disclosed in the PDF | Appendix A.2 lists them: harm label, interval (Wilson-combination Newcombe interval to Agresti–Min with a finite-population correction), policy tests (McNemar, then Wilcoxon, then group sign-flip with Holm), aggregation, design, reporting, and analyses added after the results. |
| Appendix headings render empty and Tables 9 to 11 precede Table 8 | Tables use `[H]` placement under one heading, with `\raggedbottom` in the appendix. |
| CCS concept "Software engineering education" is irrelevant | Replaced with "Software testing and debugging". |
| "Seven stages" followed by five items; "survive" for one contrast; "declines a team said it tolerates"; HarnessLens used before it is defined | Fixed. |
| Planning brief and raw review text are tracked in a public repository | `research/info.md` and `research/feedback.md` are removed from the index and ignored; they remain in the history of `v1.0-artifact`. |

## Clarified without a change in results

- Direction for H2 and H5 is now read from the group-level difference, the
  statistic that is tested, instead of pooled means. No verdict changed.
- The sequential table reports acceptance with one decimal, because exact
  probabilities are small but not zero.

## Open

- The target venue is not yet chosen. `make anon` builds a double-blind version
  (`build/main-anon.pdf`) that hides the authors, adds line numbers, and
  withholds the repository URL.
