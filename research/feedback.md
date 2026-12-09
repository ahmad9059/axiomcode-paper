# Critical audit of _How Cheap Can a Harness Audit Be?_

**My verdict: do not submit this version yet.** The research question is useful, but the manuscript currently contains numerical contradictions and statistical design problems that affect its main conclusions. It needs **major reanalysis**, followed by rewriting.

If I were reviewing it, I would recommend **rejection in its current form, with encouragement to resubmit after correcting the analysis**. The strongest reason is that several headline results cannot simultaneously be true under the paper’s own description.

I reviewed all eight pages of main.pdf[main.pdf](sandbox:/workspace/scratch/69dd6eb8d1c1/upload/main.pdf), checked the result tables visually, independently recalculated key arithmetic, and checked relevant primary publications. Page and section references below refer to that PDF. I could not reproduce the experiments because the manuscript does not provide an accessible analysis repository or artifact link. Consequently, I distinguish **definite contradictions in the manuscript** from **methodological concerns that require the code and data to resolve**. main.pdf

## What is worth preserving

The central question—**how much evaluation is needed before accepting a coding-agent harness change?**—is worth studying. Separating task selection from the accept/reject/hold decision is useful. Replaying identical recorded outcomes across policies can also support a controlled comparison of audit procedures, provided the conclusions remain conditional on those recorded outcomes.

The three-way decision is another useful feature: an audit that cannot establish safety should be distinguishable from one that accepts a change. These ideas could support a stronger paper. The current numerical findings and deployment recommendations, however, need to be rebuilt around a consistent statistical target.

---

## 1. Definite contradictions that must be resolved first

These are not matters of reviewer preference. The statements are incompatible as written.

### 1.1 The corpus construction cannot produce the reported number of comparisons

**Location: §4, p. 3; Figure 1.**

The manuscript states that:

- There are **169 retained systems**.
- They belong to **19 model groups**.
- **Every pair within each group** becomes an update.
- This produces **120 updates**.

Those counts cannot all be correct.

The smallest possible number of within-group pairs occurs when the 169 systems are distributed as evenly as possible across the 19 groups: seventeen groups of nine systems and two groups of eight.

\[
17\binom{9}{2}+2\binom{8}{2}
=17(36)+2(28)
=\boxed{668}.
\]

**The minimum is 668 pairs, not 120.**

There could be an innocent explanation: perhaps 169 is the number before an additional filter, perhaps some systems are excluded from pairing, or perhaps the implementation does not use all pairs. The paper does not describe such a step.

**Required correction:** recover the actual construction from the code and publish a selection-flow table and pair manifest. Every excluded system and pair needs a reason. The pairing rule determines the study population, its dependence structure, and whether the evaluation leaks information, so this cannot be treated as a cosmetic typo.

### 1.2 The significance tests cannot come from Table 2

**Location: Table 2 and §6.2, p. 4.**

At 50 tasks, Table 2 reports detection on the same 13 harmful updates:

| Policy            | Reported detection | Implied detected updates |
| ----------------- | -----------------: | -----------------------: |
| Random            |                23% |                  3 of 13 |
| Sensitivity       |                54% |                  7 of 13 |
| DeltaSelect-style |                54% |                  7 of 13 |

Each selector therefore detects **four more updates** than random.

But the prose gives these discordant counts:

- Sensitivity detects **seven** updates random misses, while random detects **zero** that sensitivity misses.
- DeltaSelect-style detects **eight** random misses, while random detects **one** it misses.

Both imply a net advantage of **seven**, not four.

I enumerated every paired contingency table compatible with seven detections versus three:

| Detected by both | Selector only | Random only | Exact two-sided McNemar \(p\) |
| ---------------: | ------------: | ----------: | ----------------------------: |
|                0 |             7 |           3 |                       0.34375 |
|                1 |             6 |           2 |                       0.28906 |
|                2 |             5 |           1 |                       0.21875 |
|                3 |             4 |           0 |                       0.12500 |

**The smallest possible exact two-sided p-value consistent with Table 2 is 0.125.** The reported values, **0.016 and 0.039**, cannot describe those table entries.

The quoted p-values are approximately correct for the _prose’s discordant counts_. The problem is that those counts do not match the detection totals.

**Required correction:** generate detection percentages, paired discordant counts, and statistical tests from the same decision-level output. Until then, remove the claim that these comparisons establish statistically significant superiority.

### 1.3 Table 3 reports harmful cases that the described corpus does not contain

**Location: §4 “Shape,” p. 3; Table 3 and §6.3, p. 4.**

The corpus description says the 13 harmful updates have declines ranging from **5.6 to 19.8 percentage points**.

Table 3 nevertheless reports acceptance rates for “genuinely harmful updates” in these bands:

- **≤3 percentage points**
- **3–5 percentage points**

Under the stated corpus description, both bands contain **zero harmful updates**.

The percentages must therefore come from a different population, a different label definition, synthetic experiments, or inconsistent output. The manuscript does not explain which.

A power calculation extrapolating to smaller effects does not itself produce observed gate-acceptance percentages.

**Required correction:** show the numerator, denominator, source population, and label definition for every effect band. Separate observed archive results, synthetic experiments, and analytical projections. Until this is resolved, the paper has no documented empirical basis for its small-regression acceptance claims.

### 1.4 The Lite significance comparison exceeds its sample size

**Location: §6.7, p. 5.**

The Lite replication contains **10 harmful updates**, but its detection comparison reports **12 discordant updates versus zero**.

Twelve discordant harmful cases cannot occur among ten harmful cases.

If the test instead uses all 128 comparisons, or a different outcome, that must be stated explicitly. It cannot be presented as the same harmful-detection comparison without explaining the change of population.

### 1.5 Other results also disagree with the narrative

| Location                  | Manuscript claim                                                                | What needs correction                                                                                                                   |
| ------------------------- | ------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| §6.1, p. 4                | Best detection at 100 tasks is 69%.                                             | Table 2 gives **77%** for stratified+sensitive.                                                                                         |
| §7, p. 6                  | Sensitivity is the only configuration detecting every harmful update near $50.  | Table 5 also gives 100% detection for DeltaSelect-style at **$44**, stratified+sensitive at **$48**, and cost-aware at **$48**.         |
| Introduction versus §6.8  | 48% of updates **with a non-negative average** contain a repository regression. | §6.8 reports **58/120**, a fraction of **all updates** satisfying both conditions. These are different denominators.                    |
| Conclusion versus Table 6 | Cheapest-first is worse than random, without qualification.                     | Under several reported dollar budgets, cheapest-first has **higher** detection than random. The claim needs to specify the budget unit. |

These inconsistencies make it difficult to know which results the authors intend readers to trust. Correcting them should precede additional interpretation.

---

## 2. The main statistical conclusion uses two incompatible targets

### 2.1 The “five-point floor” does not follow for the benchmark quantity the paper defines

**Location: Eq. 1 and §3.3, p. 2; Table 4, Figure 3 and §6.4, p. 5; abstract and conclusion.**

The paper defines:

\[
\Delta=\frac{1}{N}\sum_{t=1}^{N}d_t,
\]

where the \(d_t\) values are fixed recorded differences on the 500 benchmark tasks.

For that target, **observing all 500 recorded differences reveals \(\Delta\) exactly**. There is no remaining sampling uncertainty about that particular finite benchmark mean.

For a simple random sample of \(k\) tasks without replacement, the sampling variance is:

\[
\operatorname{Var}(\widehat{\Delta})
=

\left(1-\frac{k}{N}\right)\frac{S_d^2}{k}.
\]

The factor \(1-k/N\) accounts for observing an increasing fraction of the finite population. At \(k=N\), the variance is zero. Finite-population sequential methods explicitly accommodate this disappearance of uncertainty at a census. [proceedings.neurips.cc](https://proceedings.neurips.cc/paper/2020/file/e96c7de8f6390b1e6c71556e4e0a4959-Paper.pdf?utm_source=chatgpt.com)

The manuscript instead concludes that regressions below approximately five points cannot be established **even with a full run**. That does not follow for its defined finite benchmark target.

There are three distinct questions available:

| Target                                          | What is uncertain?                                                | Evidence needed                                          |
| ----------------------------------------------- | ----------------------------------------------------------------- | -------------------------------------------------------- |
| Recorded full-suite difference                  | Which already-recorded task outcomes have not yet been inspected? | The archive plus a valid sampling design.                |
| Expected performance on future tasks            | How representative are these tasks of a broader task population?  | A justified population and sampling model.               |
| Expected performance across repeated executions | How much do agent outcomes vary when rerun?                       | Repeated executions or explicitly justified assumptions. |

**The current replay directly supports the first question.** The power discussion shifts toward the second or third without redefining the target or supplying the necessary evidence.

The statement “a two-point regression needs 3,806 tasks” might arise under a particular independent-observation power approximation. It cannot establish a universal impossibility result for a fixed, fully observable 500-task archive.

### 2.2 The power calculation also needs to match the decision threshold

The gate rejects only when the interval’s upper bound is below **−2 percentage points**. That is different from testing whether the effect is below zero.

For this gate, the relevant separation is the distance from the boundary:

\[
|\Delta+\delta|.
\]

With \(\delta=2\) percentage points:

- A −2-point effect lies on the boundary.
- A −3-point effect is only one point beyond the boundary.
- A −5-point effect is three points beyond the boundary.

A power calculation based simply on the effect’s distance from zero does not describe this gate’s ability to establish harm.

The text also switches between **detecting a regression** and **certifying the absence of a regression**. Those require different hypotheses and should be analyzed separately.

### 2.3 The “half the time at every budget” explanation is mathematically wrong

**Location: introduction; §6.3, p. 4; conclusion.**

For a consistent estimate and an acceptance threshold of \(-\delta\):

- If the true effect is **above** \(-\delta\), acceptance approaches **100%** as uncertainty decreases.
- If it is **below** \(-\delta\), acceptance approaches **0%**.
- An approximately 50% argument can apply at the **boundary**, under suitable symmetry assumptions.

It does not apply to all regressions smaller than the margin.

A one-point decline is also explicitly tolerated by a two-point margin. Accepting that change is **not false acceptance under the paper’s own definition of harm**.

There is an additional boundary mismatch: the label defines harm using \(\Delta\leq-\delta\), while the point gate rejects only below \(-\delta\). Align the inequalities or specify how boundary cases are handled.

---

## 3. The evaluation protocol needs substantial revision

### 3.1 Targeted task selection and ordinary confidence intervals are not automatically compatible

**Location: Table 1 and §5, p. 3.**

Several policies deliberately select unusual tasks: those with the highest sensitivity, lowest price, greatest difficulty, or strongest correlation.

The unweighted average on such a subset is not generally a representative estimate of the whole-suite average. A selector could concentrate on tasks where the candidate deteriorates while omitting tasks where it improves.

A high probability of _changing outcome_ also does not automatically make a task informative about the **signed average change** across the full suite.

This creates two defensible approaches:

1. **Estimate the full-suite effect statistically.** Use a sampling design with known selection probabilities, appropriate weights, and uncertainty calculations that match the design.
2. **Build an empirical decision classifier.** Treat the selected task outcomes as predictive features, calibrate the accept/reject/hold rule on independent comparisons, and measure its held-out errors.

Both are legitimate research directions. The manuscript currently treats the selected subset as though ordinary paired confidence intervals automatically provide confidence about the full-suite mean.

For deterministic top-\(k\) selection, some tasks have zero probability of inclusion. Simply adding inverse-probability weights cannot repair that design without changing the sampling procedure.

**Required correction:** either introduce justified probability sampling and estimation, or describe the ranked-subset interval gate as a heuristic whose classification performance is measured empirically.

### 3.2 Majority voting over 20 repetitions changes the budget being evaluated

**Location: §5 “Protocol,” p. 3.**

The paper says stochastic policies are repeated 20 times per cell and their **majority decision** is reported.

That evaluates a **20-audit ensemble**, not the probability that one audit with budget \(k\) detects harm.

The distinction matters even in a replay. To deploy that majority decision, the procedure needs the information from all 20 samples. If fixed outcomes are cached, the appropriate task cost is the union of those samples.

For twenty independent uniform samples of 50 tasks from 500:

\[
E[\text{distinct tasks inspected}]
=

500(1-0.9^{20})
\approx\boxed{439}.
\]

That is very different from a single 50-task audit.

**Required correction:** for the single-audit question, compute the fraction of repetitions that detect, accept, reject, or hold each update. Average those indicators; do not replace them with a majority verdict. If the ensemble itself is the proposed method, account for its total information and execution cost.

### 3.3 Splitting pairs does not necessarily keep candidate outcomes out of training

**Location: §3.2, p. 2; §5, p. 3.**

The folds are defined over **update pairs**, while systems can participate in multiple pairs.

A held-out pair \((A,B)\) can therefore share systems with training pairs \((A,C)\) and \((C,B)\). At the task level:

\[
d_{AB}=d_{AC}+d_{CB}.
\]

If both training difference vectors are available, the held-out vector is reconstructible. Even if the implemented selector only uses aggregate statistics, outcomes of the held-out systems may already influence those statistics.

This means the paper’s “no leakage” claim is not established by pair-level splitting.

**Required correction:** define what information would legitimately exist at deployment, then use a compatible split. Options include system-disjoint splits, whole-model-group holdout, or chronological evaluation with genuinely unseen candidates.

Historical baseline outcomes may legitimately be available. Outcomes from the candidate being judged must not enter through another pair.

The admitted dependence between pairs also affects uncertainty estimates. Resampling individual pairs and applying an exact McNemar test as though cases were independent does not become valid merely because the limitations section acknowledges approximate independence.

### 3.4 The sequential stopping rule lacks a sequential validity argument

**Location: §5, p. 3; Table 5 and §6.6, p. 5.**

The procedure checks an ordinary interval every five tasks and stops when it first becomes decisive—up to 80 opportunities to stop.

A confidence interval valid at a predetermined sample size does not automatically retain that coverage when the stopping time depends on the observed results.

A suitable remedy is a confidence sequence or a justified group-sequential procedure. Waudby-Smith and Ramdas specifically develop confidence sequences for sampling without replacement, but their assumptions still have to match the task-selection design. An anytime-valid interval does not independently fix biased task selection. [proceedings.neurips.cc](https://proceedings.neurips.cc/paper/2020/file/e96c7de8f6390b1e6c71556e4e0a4959-Paper.pdf?utm_source=chatgpt.com)

The current procedure could still be evaluated as a heuristic. What is unsupported is treating its interval interpretation as an established guarantee and turning the replay result into a general recommendation to stop whenever that interval decides.

---

## 4. The corpus supports narrower claims than the manuscript makes

### 4.1 These are historical system comparisons, not demonstrated maintenance updates

**Location: abstract, §4 and §8.**

The paper acknowledges that the pairs are different scaffolds rather than successive commits to one harness.

Ordering two leaderboard submissions by date does not demonstrate a maintenance relationship. Nor does sharing a model name and task split establish that only the harness changed. Reasoning settings, attempt counts, auxiliary models, execution budgets, evaluator versions, and environment configurations also need to be controlled or documented.

A defensible description is:

> Historical same-model system comparisons used to simulate audit decisions.

If the paper wants to make claims about routine harness maintenance, it needs genuine before/after edits with identifiable configuration changes and matched execution conditions.

### 4.2 A resolve-rate threshold cannot establish that a submission is complete

**Location: §4, p. 3; §8, p. 6; Appendix A.4.**

The manuscript assumes every unlisted task was evaluated and unresolved, and says the 15% resolve-rate floor removes plausible partial evaluations.

That is not a valid completeness check.

For example, evaluating 100 tasks and solving 80 would pass a 15%-of-500 threshold while leaving 400 tasks unevaluated.

**Required correction:** verify coverage from task IDs, predictions, and evaluation reports. Distinguish missing outcomes, infrastructure failures, and evaluated failures. If completeness cannot be established, exclude the record or report bounds under different missing-outcome assumptions.

### 4.3 The harmful label selects already-clear regressions

**Location: §3.3, p. 2.**

The paper requires both a decline beyond the margin and a bootstrap interval excluding zero.

If the target is the recorded finite-suite effect, that effect is already known from the complete archive. Adding a significance filter changes the study population from “all harmful recorded changes” to “changes that also pass a separate evidence threshold.”

That can exclude difficult small regressions—the cases most relevant to the motivation—and make detection appear easier.

The current corpus’s minimum harmful effect of 5.6 points makes this especially consequential.

**Required correction:** separate the effect-based label from any confidence-based population inference. Report results for all cases meeting the chosen operational harm definition.

### 4.4 Thirteen harmful cases cannot establish dependable future performance

Reporting “13 of 13 detected in this corpus” is legitimate if the underlying data are correct. It does not establish near-certain detection of future changes.

Even under the favorable assumption of 13 independent cases, zero observed misses leaves a one-sided 95% binomial upper bound of approximately **20.6%** on the miss probability. Shared-system dependence further complicates the interpretation.

The paper also needs a fuller account of useful and neutral updates. An audit that rarely accepts harmful changes because it holds almost everything can be safe but operationally expensive.

Report the full three-way decision distribution by truth class, with the denominator of every rate explicit.

### 4.5 The dollar results are reference-price scenarios

**Location: Eq. 2; §4 “Cost”; §8 “Cost model.”**

The cost model uses \(2c_t\), but the price evidence comes from 39 mini-SWE-agent runs while outcomes span heterogeneous systems.

That supports a comparison under an estimated common price schedule. It does not establish that each historical baseline/candidate pair would actually cost the reported amount.

Where available, paired cost should be:

\[
C(S)=\sum_{t\in S}\left(c_{A,t}+c_{B,t}\right).
\]

The paper should explain price aggregation, missing-cost imputation, baseline reuse, and whether model spend excludes grading infrastructure and other overhead.

Table 5 also needs to state whether mean tasks and dollars are averaged over **all updates** or only **harmful updates**. Cheap acceptance of useful changes can reduce the overall mean without showing that harmful changes are detected for $51.

### 4.6 Several limitations are presented as guarantees without support

**Location: §8, p. 6.**

These claims need qualification:

- Live detection is not established to be bounded above by replay detection.
- Additional execution noise is not established to preserve policy rankings.
- Shared contamination does not automatically cancel in binary paired outcomes.

A more accurate statement is that live performance, ranking stability, and contamination effects are **not identified by this replay**.

---

## 5. The novelty claim needs narrowing, and several references need correction

### 5.1 Closest prior work overlaps with more of the contribution than §2 acknowledges

| Prior work                             | Relevant overlap                                                                                                                                 | Consequence for this paper                                                                                                                                                                                                                    |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **HarnessLens**, reference [20]        | Appendix C.2.2 holds stored candidate/current comparisons fixed and re-scores acceptance decisions under two gates, using 19 paired comparisons. | Holding comparisons fixed and evaluating decisions is not, by itself, a new distinction. [arxiv.org](https://arxiv.org/html/2608.27311v1?utm_source=chatgpt.com)                                                                              |
| **Beyond Prompts**, reference [22]     | Reports worst-condition lift, repeatability, and a budget-dependent reliability measure for the selected harness.                                | Prior work cannot be characterized simply as reporting average improvement. Its target differs from this paper’s proposed conditional gate errors. [ACL Anthology](https://aclanthology.org/2026.findings-emnlp.1455/?utm_source=chatgpt.com) |
| **DeltaSelect**, reference [3]         | Uses conservative correlation ranking, per-task calibration and weighting, and a budget scan that continues past unaffordable tasks.             | The manuscript’s simplified binary correlation policy is an inspired baseline, not a faithful replication of the published method. [arxiv.org](https://arxiv.org/html/2609.19607v1?utm_source=chatgpt.com)                                    |
| **Stop Guessing When to Stop Testing** | Studies sequential evaluation, efficiency versus reliability, and stopping rules involving minimum detectable effects.                           | This is directly relevant omitted work for the sequential audit and power discussion. [ACL Anthology](https://aclanthology.org/2026.findings-acl.43/?utm_source=chatgpt.com)                                                                  |

A potentially defensible contribution remains:

> Measuring budget-dependent accept/reject/hold errors on a fixed corpus of archived coding-agent comparisons, using complete recorded suite outcomes as the reference.

That is narrower and more precise than claiming prior work does not evaluate decisions or reliability. Its novelty still needs to be demonstrated through a careful comparison of targets, datasets, and methods.

Also distinguish:

\[
P(\text{accept}\mid\text{harmful})
\quad\text{from}\quad
P(\text{harmful}\mid\text{accept}).
\]

The first is the false-acceptance rate among harmful changes. The second is the risk associated with an accepted change and depends on how frequently harmful changes occur. The introduction’s discussion of what a maintainer needs “when the gate says ship” should make this distinction explicit.

### 5.2 Newcombe reference [15] conflates two different papers

The cited pages, **17(8):873–890**, belong to Newcombe’s work on **independent proportions**.

The paired-data article relevant to the claimed method is:

**Newcombe, R. G. (1998). “Improved confidence intervals for the difference between binomial proportions based on paired data.” _Statistics in Medicine_, 17(22), 2635–2650.** [onlinelibrary.wiley.com](<https://onlinelibrary.wiley.com/doi/10.1002/(SICI)1097-0258(19981130)17:22%3C2635::AID-SIM954%3E3.0.CO;2-C?utm_source=chatgpt.com>)

This proves a bibliography error. It does **not** prove that the implementation used the wrong formula. The actual gate code must be inspected.

### 5.3 The observation-masking claim changes the cost comparator

Section 2 says masking matches summarization at half the cost.

The cited source reports approximately halving cost **relative to the raw agent**, while matching or sometimes slightly exceeding summarization’s solve rate. Those are different comparisons. Correct the sentence to preserve the original denominator. [arxiv.org](https://arxiv.org/abs/2508.21433?utm_source=chatgpt.com)

### 5.4 Other reference corrections

Reference [18] gives incorrect surnames for the second and third OpenHands authors. They are **Boxuan Li** and **Yufan Song**. The canonical record also notes acceptance at ICLR 2025. [arxiv.org](https://arxiv.org/abs/2407.16741?utm_source=chatgpt.com)

Reference [22] should preferably use the published **Findings of EMNLP 2026** record, available since October 2026. [ACL Anthology](https://aclanthology.org/2026.findings-emnlp.1455/?utm_source=chatgpt.com)

These are straightforward corrections, but the Newcombe mismatch has greater significance because it concerns the central statistical method.

---

## 6. Reproducibility is currently incomplete

**Location: scope statement, conclusion and Appendix A.**

The manuscript repeatedly says the artifact is released and every number is reproducible. Appendix A lists directories and script names, but provides **no repository URL, archive DOI, or artifact revision**.

This does not establish that the artifact is absent. It establishes that a reader cannot access it from the manuscript.

The minimum reviewable artifact should contain:

- The exact system and pair manifests, inclusion rules, and exclusion reasons.
- The task-by-system outcome matrix, with missing outcomes represented explicitly.
- Model/configuration metadata and fold assignments.
- Per-task costs and imputation rules.
- The actual paired interval and sequential stopping implementations.
- Decisions for every update, policy, budget, gate, and repetition.
- One documented command that regenerates the paper’s tables and figures.

The claim that generated numbers prevent manuscript drift is also too strong: the PDF currently contains several table/prose disagreements. Automated output needs checks that rates, denominators, paired comparisons, and written claims agree.

---

## 7. A practical revision plan

### Step 1: Recover a coherent result set

Resolve the pair count, missing small-effect bands, Table 2 comparisons, and Lite denominator first.

Do not patch individual numbers by hand. Determine which experiment configuration produced each table, then regenerate everything from one documented output.

### Step 2: Commit to the finite-replay question

The fastest defensible route is to study the recorded benchmark mean.

Under that scope:

- Remove the universal five-point impossibility claim.
- Include evaluation through all 500 tasks.
- Separate finite-suite truth from uncertainty about future tasks or repeated runs.
- Align the harmful label and gate boundary.

A suitable working title would be:

**“Budgeted Regression Auditing of Coding Agents: A Finite-Benchmark Replay Study.”**

### Step 3: Repair selection, estimation, and stopping together

Begin with valid uniform and stratified sampling baselines. Add a randomized sensitivity-based design only with appropriate estimation and uncertainty calculations.

Alternatively, retain deterministic rankings as explicitly empirical classifiers and calibrate them on genuinely independent comparisons.

Use a sequential method justified for the chosen design. Replacing the interval alone is insufficient.

### Step 4: Fix the evaluation unit and information boundary

Evaluate individual audits across repetitions instead of majority-voting at a nominal single-audit budget.

Prevent candidate outcomes from entering through other pairs. Report shared endpoints and uncertainty at a defensible grouping level.

### Step 5: Report operational tradeoffs completely

For every policy, report harmful detection, harmful acceptance, holds, useful-update rejection, and cost by truth class. Distinguish fixed-task budgets from dollar budgets and measured expenditure from reference-price scenarios.

For small effects, obtain genuine examples or clearly labeled synthetic scenarios. Do not present analytical extrapolation as observed evidence.

### Step 6: Rewrite the claims after the corrected results exist

Retain only conclusions supported by the regenerated analysis. Narrow the novelty statement, correct the references, and release the artifact.

If the intended contribution remains about **live harness maintenance**, add a separate experiment involving genuine edits and repeated execution. The archive replay can support that experiment, but cannot substitute for it.

**The immediate priority is recovering the pair manifest and per-repetition decision grid.** Those two files, together with the gate implementation, will determine whether this is primarily a reporting failure or whether the experiment itself needs to be rebuilt. The research question can survive this audit; the current headline findings should not be carried forward without that verification.
