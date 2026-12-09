Ahmad, **harness engineering is a viable research area for you**, especially because much of the work involves software architecture, testing, Linux environments, observability, and CI rather than training large models.

After reviewing original papers and technical reports, my strongest recommendation is:

> **Study whether inexpensive evaluation methods can reliably detect harmful updates to AI coding-agent harnesses.**

My second choice is **reliable model handoffs when the repository changes during an interrupted task**. That would connect well to building a harness that supports multiple model providers.

The field already has substantial prior work. A publishable project needs a precise question, a meaningful comparison, and evidence that explains when a technique helps or fails. Below, I distinguish **what existing research demonstrates** from **research directions I propose based on its limitations**.

I also prepared a **16-page research brief with six topic options, an experimental protocol, a roadmap, and 29 linked references**:

:chatgpt-content-reference{index="25"}[Harness_Engineering_Research_Brief.pdf](sandbox:/workspace/scratch/69dd6eb8d1c1/output/pdf/Harness_Engineering_Research_Brief.pdf)

**Research cutoff: 21 October 2026.** This is a targeted literature review. Several recent sources are preprints; I identify publication status where it was verified.

---

## 1. What exactly would you research?

I’m interpreting **harness engineering** as designing the execution system around an AI agent, particularly a coding agent.

For example, the model may decide to inspect a file, change some code, and run tests. The harness determines:

| Part of the harness    | Decisions it controls                                                                |
| ---------------------- | ------------------------------------------------------------------------------------ |
| **Task instructions**  | How requirements, constraints, and completion conditions are represented.            |
| **Context management** | Which information the model sees; when history is removed or summarized.             |
| **Memory and state**   | What survives a restart, and whether remembered information is still valid.          |
| **Tools**              | How the agent searches, edits files, runs commands, and receives errors.             |
| **Recovery**           | What happens after a timeout, interrupted process, failed command, or lost response. |
| **Verification**       | Which checks run and what evidence is required before declaring success.             |
| **Permissions**        | Which actions are allowed and how restrictions are enforced.                         |
| **Measurement**        | How quality, cost, latency, and reliability are evaluated.                           |

An **agent harness** makes the agent operate. An **evaluation harness** runs experiments and grades the resulting behavior. Your paper should distinguish them because you may improve one while using the other to measure the improvement. Anthropic makes this distinction explicitly in its evaluation guidance. [anthropic.com](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents?utm_source=chatgpt.com)

A useful research framing is:

\[
\text{Outcome}
=

f(\text{model},\text{harness},\text{task},\text{environment},\text{budget})
\]

This is a conceptual relationship, not a predictive equation. It explains why “Model A scored higher than Model B” can be misleading when their tools, budgets, and execution environments also differ.

**You can conduct valuable research by changing one small part of this system and measuring its effect carefully.**

---

## 2. What has already been studied?

These are the papers I would use to establish the foundation of your literature review.

| Work                                                                                 | What it contributes                                                                                                                                   | Implication for your topic                                                                                                                                                                                        |
| ------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **SWE-agent — NeurIPS 2024**                                                         | Studies how an agent’s interface for navigating, editing, and testing code affects performance.                                                       | Tool-interface design is an established research direction. [papers.nips.cc](https://papers.nips.cc/paper_files/paper/2024/hash/5a7c947568c1b1328ccc5230172e1e7c-Abstract-Conference.html?utm_source=chatgpt.com) |
| **The Complexity Trap — 2025**                                                       | Compares removing older tool observations with model-generated summarization. Its arXiv record identifies a NeurIPS-associated DL4C workshop version. | “Add better summaries” needs a contribution beyond the basic comparison. [arxiv.org](https://arxiv.org/abs/2508.21433?utm_source=chatgpt.com)                                                                     |
| **An Empirical Study of Harness Design for Coding Agents — September 2026 preprint** | Evaluates 176 configurations involving planning, tools, context strategies, and budgets.                                                              | Generic component comparisons already have strong nearby work. [arxiv.org](https://arxiv.org/abs/2609.20804?utm_source=chatgpt.com)                                                                               |
| **Agentic Harness Engineering, or AHE — 2026 preprint**                              | Automatically modifies harness components using execution evidence.                                                                                   | Automatic harness improvement is already an active research topic. [arxiv.org](https://arxiv.org/abs/2604.25850?utm_source=chatgpt.com)                                                                           |
| **HarnessLens — August 2026 preprint**                                               | Selects behavior-relevant tasks when evaluating proposed harness changes.                                                                             | Selective verification is an existing method you should compare against. [arxiv.org](https://arxiv.org/abs/2608.27311?utm_source=chatgpt.com)                                                                     |
| **DeltaSelect — September 2026 preprint**                                            | Chooses a small evaluation task set within a monetary budget.                                                                                         | Affordable harness A/B testing already has a direct baseline. [arxiv.org](https://arxiv.org/abs/2609.19607?utm_source=chatgpt.com)                                                                                |
| **Beyond Prompts / PRISM — September 2026; EMNLP acceptance stated on arXiv**        | Studies harness optimization, held-out improvement, and selection reliability.                                                                        | A new paper must explain which evaluation decision it isolates. [arxiv.org](https://arxiv.org/abs/2609.05736?utm_source=chatgpt.com)                                                                              |
| **Finding the Right Fit — October 2026 preprint**                                    | Examines interactions between models, harnesses, and tasks.                                                                                           | Comparing complete frameworks alone is unlikely to be a sufficiently distinctive contribution. [arxiv.org](https://arxiv.org/abs/2610.00917?utm_source=chatgpt.com)                                               |

Industry reports provide additional motivation. Anthropic describes structured progress artifacts and handoffs for long-running agents, while OpenAI describes repository organization and automated feedback that support agent development. These are useful engineering accounts, but their evidence should be distinguished from controlled research experiments. [anthropic.com](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents?utm_source=chatgpt.com)

### What this means for publication

A project such as “a multi-model CLI with memory, tools, retries, and a dashboard” can be useful software. To make it a research paper, attach it to a question such as:

> Under which conditions does this memory policy preserve correctness after a model switch, and how much does that preservation cost?

The contribution could be:

- **An empirical finding:** existing methods fail under a specific, reproducible condition.
- **A method:** a narrowly defined mechanism improves that condition.
- **A benchmark:** validated tasks expose a capability that existing evaluations miss.
- **A replication and extension:** a published result changes under better controls or a meaningful new setting.

You do not need all four in one paper.

---

## 3. Six research problems worth considering

The ranking below is my assessment of **fit, feasibility, and clarity of contribution**. These are candidate gaps, not claims that nobody has studied the exact combination.

| Rank  | Research direction                                             | Best reason to choose it                                                        |
| ----- | -------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| **1** | Detecting harness regressions with a limited evaluation budget | Clearest connection to CI and an explicit gap in existing comparisons.          |
| **2** | Model handoffs after repository changes                        | Strong connection to a future harness supporting multiple providers.            |
| **3** | Recovery under combined failures                               | Good systems and DevOps research with observable failure mechanisms.            |
| **4** | Choosing verification checks under a time budget               | Closest to practical web application development.                               |
| **5** | Separating the causes of tool-interface improvements           | Focused implementation and a clear experimental question.                       |
| **6** | Preserving policies across compaction and handoff              | Interesting security/context problem, but needs the most careful novelty check. |

### Topic 1: Can a cheap evaluation miss a harmful harness update?

**This is my strongest recommendation.**

Suppose you change a harness to shorten tool output. It uses fewer tokens and handles routine tasks faster. However, it sometimes removes an error message needed to solve a difficult task.

A small evaluation suite reports improvement. Should the update be accepted?

That is a concrete maintenance problem: **a change can improve the average while breaking an important subset of behavior**.

There is direct motivation in the literature. In AHE’s own experiment, its predictions of which tasks would regress had only **11.1% regression recall**. That is a result from that particular experiment, not a failure rate for all harnesses. [arxiv.org](https://arxiv.org/html/2604.25850v4?utm_source=chatgpt.com)

DeltaSelect explicitly leaves equal-cost comparisons against simple selection methods unresolved. HarnessLens identifies limitations involving model coverage and its use of session/trial counts rather than normalized monetary cost. [arxiv.org](https://arxiv.org/html/2609.19607v1?utm_source=chatgpt.com)

**Research question**

> At the same evaluation budget, which task-selection policy best detects harmful coding-harness updates while still accepting useful ones?

**Possible contribution**

Create a corpus of harness updates, then give every evaluation method the **same updates** to judge. Compare missed regressions, rejected improvements, uncertainty, and actual expenditure.

**What you would build**

A small experiment runner that evaluates changes to context limits, retries, tool output, diagnostics, or completion rules. It could later become a CI check for a harness repository.

**Why it is promising**

The result remains useful if a simple random or stratified sample performs best. Your paper can explain when more complicated evaluation methods justify their cost.

---

### Topic 2: What happens when a different model resumes code that has changed?

Consider this sequence:

1. An agent makes progress and records that tests pass.
2. The task pauses.
3. A developer changes a related file.
4. Another model resumes using the old notes.
5. The successor treats outdated evidence as current.

The successor needs to solve the original task, preserve the developer’s legitimate change, and recognize which observations are stale.

**What already exists**

Handoff Debt studies takeover from interrupted tasks while freezing repository state. Handoff Tax studies model switching while preserving the repository. SWE-Touch studies user changes during ongoing agent work. [arxiv.org](https://arxiv.org/abs/2606.02875?utm_source=chatgpt.com)

**Candidate research question**

> Does switching the model amplify the difficulty of resuming a task after the repository changes?

A clean experiment has four conditions:

|                             | Repository unchanged   | Repository changed         |
| --------------------------- | ---------------------- | -------------------------- |
| **Same model resumes**      | Continuation control   | Effect of workspace change |
| **Different model resumes** | Effect of model switch | Combined condition         |

Fork the **same predecessor checkpoint** into each condition. Compare raw history, structured notes, and a representation that marks outdated evidence.

Code-bound evidence and memory-validity mechanisms already exist in Assay and TRACE. Treat these as related methods or baselines; hashing files or attaching provenance is not, by itself, the new contribution. [arxiv.org](https://arxiv.org/abs/2609.36170?utm_source=chatgpt.com)

**Measure**

- Correctness of the original repair.
- Preservation of the new user change.
- Unnecessary rereading and retesting.
- Reliance on stale evidence.
- Successor cost and total workflow cost.

Start with **compatible user changes that have independent tests**. Otherwise, an agent might “succeed” simply by deleting the collaborator’s work.

**Working title**

_When Handoffs Go Stale: Evaluating Coding-Agent Model Switching under Repository Changes._

This is especially relevant if you want your eventual product to support switching between providers during a task.

---

### Topic 3: Do recovery mechanisms interfere when failures happen together?

A retry rule can help after a request fails before execution. The same retry can cause problems when execution succeeded but its acknowledgement was lost.

Now add another complication: the agent’s last observation is stale.

The research question becomes more interesting than “does retrying help?”

> Are two individually helpful recovery mechanisms still helpful when their failure conditions occur together?

AgentCheck explicitly states that it evaluates one fault at a time and does not evaluate compound or cascading failures. AgentChaos already provides runtime fault injection, so a new project should target a specific interaction rather than introduce generic chaos testing again. [arxiv.org](https://arxiv.org/html/2607.11098v3?utm_source=chatgpt.com)

**Possible experiment**

Choose one local workflow and two faults:

- Fault A: a missing or delayed acknowledgement.
- Fault B: a stale read or changed workspace.

Compare no fault, A, B, and A+B. Separately compare the baseline, each mitigation, and both mitigations.

**Measure**

- Whether the task recovers correctly.
- Duplicate or lost effects.
- Incorrect completion claims.
- Failures introduced by the mitigation.
- Time and cost needed to recover.

Use an instrumented filesystem or local service so the evaluator can distinguish **what actually happened** from **what the agent believes happened**.

**Working title**

_When Recovery Mechanisms Interfere: Compound-Fault Evaluation of Coding-Agent Harnesses._

This fits your systems background, but keeping the initial workflow small will be important.

---

### Topic 4: Which verification check should a web coding agent run next?

A web development agent may be able to:

- Run a type checker.
- Start the application.
- Test an API.
- Exercise a browser interaction.
- Inspect a screenshot.
- Measure performance.

These checks detect different problems and consume different amounts of time.

A recent verification-surface study already compares checking tools across web applications. LoopArena also separates a controller’s decisions from a fixed coding worker. Therefore, the opportunity is a **specific allocation question**, such as choosing checks under a real time limit and unfamiliar failure categories. [arxiv.org](https://arxiv.org/abs/2608.28795?utm_source=chatgpt.com)

**Research question**

> Under the same wall-clock budget, can a harness choose verification checks that leave fewer defects undetected than a fixed checking sequence?

**Experiment**

Use validated web repair tasks. Hold the worker model fixed and compare:

- A fixed verification sequence.
- Checks selected by the coding model.
- A simple rule-based selection policy.
- An appropriate existing controller method.

Reserve whole repositories or defect categories for evaluation.

**Measure**

Successful repairs, defects left at submission, false completion, test execution time, and model cost.

**Why this suits you**

You already understand the difference between “the app builds,” “the endpoint works,” and “the user flow works.” That practical knowledge can help you create stronger tasks and graders.

**Main difficulty**

The dataset and ground truth may require more work than the selection algorithm.

---

### Topic 5: Why do structured tools help some agents?

Suppose a structured editing tool performs better than a shell-only interface. Several things may have changed together:

- The instructions.
- File-state tracking.
- Automatic diagnostics.
- The size of each editing operation.
- The information returned after an edit.

Which one caused the improvement?

The September empirical harness study explicitly acknowledges that its action-space comparison bundles several of these mechanisms. [arxiv.org](https://arxiv.org/html/2609.20804v1?utm_source=chatgpt.com)

**Research question**

> How much of the benefit attributed to structured tools comes from automatic diagnostics and state tracking?

**Possible experiment**

Start with a small factorial design:

|                        | Diagnostics off | Diagnostics on    |
| ---------------------- | --------------- | ----------------- |
| **State tracking off** | Baseline        | Diagnostic effect |
| **State tracking on**  | Tracking effect | Combined effect   |

Keep the available operations and prompt content as consistent as possible.

**Measure**

Correct patches, invalid edits, delay before detecting a problem, tool calls, and cost.

The contribution would be an explanation of **why a mechanism helps particular models or tasks**. You would not need to claim one interface is universally superior.

This is a manageable option if you want a focused empirical paper with less infrastructure work.

---

### Topic 6: Do policies survive paraphrasing, compaction, and handoff?

A harness may require the agent to preserve user edits, validate the current code before completion, or obtain approval before a particular action.

Those requirements can be weakened when they are summarized or passed to another model.

Natural-Language Agent Harnesses studies policies as explicit, executable documents, while HarnessSecurity-Bench already evaluates protective mechanisms around coding agents. A new study should choose a precise contract and a precise transformation. [arxiv.org](https://arxiv.org/abs/2603.25723?utm_source=chatgpt.com)

**Candidate research question**

> Which policy representations preserve externally checkable requirements after context compaction or a model handoff?

**Experiment**

Compare:

- Original policy text.
- Controlled paraphrases.
- Structured policy state.
- Code-enforced rules.

Use a synthetic environment with observable allowed and disallowed actions.

**Measure**

Constraint preservation, unauthorized attempts, completed unauthorized actions, legitimate task success, and additional interaction cost.

This is attractive if you want a security-oriented paper. However, it has **substantial nearby work**, so I would perform another targeted novelty review before choosing it.

---

## 4. The paper I would recommend you actually start

### Working title

**How Reliable Are Budget-Constrained Regression Tests for Coding-Agent Harnesses?**

### Central claim to investigate

> We measure which inexpensive evaluation policies best distinguish useful and harmful coding-harness updates, and identify the conditions under which their decisions become unreliable.

This is a claim your experiments can support, qualify, or reject.

### A. Isolate the evaluation decision

Give every method the **same candidate updates**.

Otherwise, one method could appear better because it generated better updates, rather than because it evaluated them more accurately.

This distinction matters because PRISM already evaluates complete optimization procedures and their selection reliability. Its main fairness constraint is inner-model rollout count, with monetary cost reported as a diagnostic. Your proposed study would isolate the selector and account for the full cost of its decision. [arxiv.org](https://arxiv.org/html/2609.05736v2?utm_source=chatgpt.com)

### B. Use one inspectable harness first

Pin:

- The harness commit.
- Model identifier and reasoning settings.
- Prompts and tool definitions.
- Repository and container versions.
- Resource limits.
- Grading rules.

Start with one primary model. Add a second model for a bounded transfer experiment once the method works.

This keeps the study interpretable and reduces the chance that version changes explain the result.

### C. Build a diverse update corpus

Candidate update families could include:

| Update family | Example change                                     |
| ------------- | -------------------------------------------------- |
| Context       | Earlier compaction or a smaller context allowance. |
| Tool output   | More aggressive output truncation.                 |
| Recovery      | A different retry or timeout policy.               |
| Diagnostics   | Automatic feedback after an edit.                  |
| Completion    | A changed rule for when verification is required.  |

Combine real maintenance changes with **clearly labeled controlled mutations**.

Do not label an update “harmful” merely because you designed it to be harmful. Determine its observed effect through an independent audit, and retain an **uncertain** category where evidence is insufficient.

For planning, approximately **15–25 diverse updates** could support an initial comparative study. The final allocation should come from pilot costs and variance, not this number alone.

### D. Separate what the selector knows from what the audit knows

```mermaid
flowchart TD
    U["Same harness updates"] --> S["Budgeted evaluation policies"]
    T["Versioned task pool"] --> S
    S --> D["Accept, reject, or inconclusive"]
    U --> A["Independent audit runs"]
    T --> A
    D --> M["Decision errors and cost"]
    A --> M
```

Keep three information pools separate:

1. **Development data:** used to tune policies, correlations, and cost estimates.
2. **Budgeted evaluation data:** observations the selector pays to obtain for a current update.
3. **Independent audit data:** fresh evidence used to assess whether its decision was correct.

The selector must not inspect the audit results. It also must not inspect full candidate trajectories before claiming it selected only a few inexpensive tasks.

### E. Include simple baselines

Compare at least:

| Method                                 | Purpose                                                   |
| -------------------------------------- | --------------------------------------------------------- |
| Random selection                       | Establishes whether sophistication adds value.            |
| Cheapest-first                         | Tests whether inexpensive tasks explain the savings.      |
| Stratified random                      | Preserves coverage of predefined task groups.             |
| DeltaSelect                            | Provides a directly relevant published method.            |
| A documented behavior-aware adaptation | Tests whether selecting tasks related to an update helps. |

When isolating task selection, use a common acceptance rule. If you instead compare complete published gates, state that as a separate research question.

An adapted implementation should be described as an adaptation, not as an exact reproduction.

### F. Measure more than average success

Your main outcomes should include:

| Metric                | Meaning                                                                   |
| --------------------- | ------------------------------------------------------------------------- |
| **False acceptance**  | Among independently confirmed harmful updates, how many were accepted?    |
| **False rejection**   | Among confirmed useful updates, how many were rejected?                   |
| **Inconclusive rate** | How often did the method exhaust its budget without enough evidence?      |
| **Task-group harm**   | Did an update damage a particular category despite improving the average? |
| **Decision cost**     | What did selection, execution, retries, and verification actually cost?   |
| **Decision time**     | How long did the process take?                                            |

A method that rejects everything will catch harmful updates, but it will also block useful work. That is why false rejection and inconclusive decisions matter.

Predefine a practically meaningful regression margin. **Failure to find a statistically significant difference does not establish that two versions are equivalent.**

### G. Make the statistical claim match the experiment

This is especially important for a first paper:

**Thousands of agent runs do not necessarily mean thousands of independent research cases.**

If you evaluate eight harness updates on many tasks, you still have only eight update cases for an update-level claim.

For example, even zero misses among eight independent harmful updates gives a one-sided 95% binomial upper bound of roughly **31%** on the miss rate. It does not establish that the true miss rate is close to zero.

Use repeated runs to measure execution variation, preserve uncertainty in the audit, and report results by update family and repository where possible. A supervisor familiar with empirical methods can help you choose the final analysis.

---

## 5. Benchmarks, stack, and resource requirements

### Benchmarks I would consider

| Resource                       | Appropriate role                                                         |
| ------------------------------ | ------------------------------------------------------------------------ |
| **Terminal-Bench with Harbor** | Terminal workflows and containerized agent execution.                    |
| **SWE-rebench V2**             | Broader repository and language coverage for held-out sampling.          |
| **SWE-bench Verified**         | Reproducing historical baselines and comparing with related papers.      |
| **SWE-Bench Pro V2**           | Later validation on longer, more complex repository work.                |
| **LoopArena**                  | Lower-cost controller experiments for verification or stopping research. |

Harbor is evaluation infrastructure, while Terminal-Bench is a task benchmark. SWE-rebench V2 provides executable tasks across languages and repositories, but its tasks still need screening for the purpose of your experiment. [tbench.ai](https://www.tbench.ai/news/announcement-2-0?utm_source=chatgpt.com)

Version selection matters. The official **SWE-Bench Pro V2** release of 22 September 2026 contains **642 tasks across 11 repositories**, after removing 89 invalid tasks from the earlier release. Record the exact snapshot rather than writing only the benchmark name. [labs.scale.com](https://labs.scale.com/leaderboard/swe_bench_pro_public_v2?utm_source=chatgpt.com)

### Experimental controls that are worth the effort

Validate that the reference patch passes and the unrepaired task fails its intended check. Grade submitted patches in a clean environment. Keep reference solutions and hidden graders away from the agent.

Also separate setup failures from agent-caused failures using a rule written before final evaluation.

Infrastructure can materially affect results: Anthropic reported a six-percentage-point difference between its most- and least-resourced Terminal-Bench configurations. That is a reason to control resources, not a universal estimate of infrastructure noise. [anthropic.com](https://www.anthropic.com/engineering/infrastructure-noise?utm_source=chatgpt.com)

### A practical implementation stack

My suggested stack is:

- **Python** for experiment orchestration and analysis.
- **Docker or Harbor** for isolated execution.
- **Git** for harness versions and candidate diffs.
- **JSONL or Parquet** for immutable run records.
- **SQLite** if you need a small searchable run index.
- Existing task test runners for grading.
- A TypeScript viewer only if inspecting traces becomes difficult.

The minimum implementation needs a model adapter, harness adapter, experiment manifest, cost recorder, selection policies, and independent audit runner.

You can develop this on your laptop. Larger benchmark batches may need more storage, RAM, or parallel compute. Official SWE-bench guidance recommends at least **16 GB RAM and 120 GB free storage** for its evaluation harness. No foundation-model training GPU is required if inference uses APIs. [SWE-bench](https://www.swebench.com/SWE-bench/reference/harness/?utm_source=chatgpt.com)

### Start with a small cost pilot

An illustrative pilot is:

\[
20\text{ tasks}
\times 1\text{ model}
\times 4\text{ harness versions}
\times 2\text{ repetitions}
=160\text{ agent runs}
\]

Use that pilot to establish:

- Whether environments and grading work consistently.
- Whether updates produce measurable effects.
- Whether every cost can be reconstructed.
- Whether the main experiment fits your budget.

For scale, a matrix of 60 tasks, two models, nine versions, and three repetitions already requires **3,240 runs**, before additional independent validation.

A stored outcome matrix can support inexpensive policy simulations, but replay must reveal only the information each policy would legitimately obtain. Fresh live runs should confirm the principal conclusions.

Keep **three cost accounts**: building calibration data, judging a new update, and conducting the independent research audit. That prevents shared experimental work from being mistaken for a method’s operational cost.

---

## 6. A realistic path from topic to publication

I would use the following as a planning schedule, assuming part-time work and access to a supervisor.

| Period          | Main deliverable                                                      |
| --------------- | --------------------------------------------------------------------- |
| **Weeks 1–2**   | Literature comparison and a one-page proposal with one main question. |
| **Weeks 3–4**   | Reproduced baseline and cost/variance pilot.                          |
| **Weeks 5–7**   | Validated tasks, diverse updates, frozen budgets and analysis plan.   |
| **Weeks 8–11**  | Primary experiments and failure analysis.                             |
| **Weeks 12–14** | Bounded transfer study and fresh validation.                          |
| **Weeks 15–16** | Paper draft, reproducibility artifact, review, and venue selection.   |

This is an estimate. Dataset repair and noisy measurements can extend it.

### What the paper should contain

A strong structure would be:

1. **Problem:** the real maintenance decision and why a wrong decision matters.
2. **Related work:** the exact difference from harness optimization and selective evaluation.
3. **Study design:** updates, tasks, models, budgets, information boundaries, and hypotheses.
4. **Methods:** baselines and any justified improvement.
5. **Results:** an answer to each question, with uncertainty and cost.
6. **Failure analysis:** concrete mechanisms behind the results.
7. **Limitations:** task quality, contamination, limited updates/models, correlated observations, and grader limits.
8. **Artifact:** runnable scripts, configurations, permitted data, and a reproduction guide.

A negative result can be valuable. For example:

> More expensive behavior-aware selection did not outperform stratified random sampling under these budgets and update families.

That would need careful evidence, but it can be a meaningful finding.

### Where to publish

Discuss **empirical software-engineering venues and agents-for-software-engineering workshops** with your supervisor.

ESEM explicitly includes controlled experiments and replication studies. FSE also welcomes replication and reproducibility artifacts. These demonstrate venue fit; they do not imply that the cited submission windows remain open or that acceptance is likely. [ESEIW 2026](https://conf.researchr.org/track/eseiw-2026/eseiw-2026-emerging-results-and-vision-track?utm_source=chatgpt.com)

A preprint can make the work publicly available, but **arXiv availability and peer-reviewed acceptance are different statuses**. Choose a target track before final formatting and check its current policies.

---

## 7. What I recommend you do first

Read these five papers in this order:

1. **An Empirical Study of Harness Design for Coding Agents** — understand the components and experimental controls.
2. **AHE** — understand automatic harness changes and their unintended effects.
3. **HarnessLens** — understand behavior-based selective verification.
4. **DeltaSelect** — understand inexpensive evaluation subsets.
5. **Beyond Prompts / PRISM** — understand existing work on selection reliability.

Their links and publication-status notes are in the brief.

For each, record: the question, editable components, models, tasks, budget definition, repetitions, decision rule, limitations, and available artifacts. That comparison will become the basis of your related-work section.

**My recommendation is to start with budget-constrained regression detection.** It has a clear engineering use, explicit unresolved comparisons, and a manageable implementation path. Your first deliverable should be a one-page proposal and a reproducible pilot.

If you decide that the research should directly support a future harness that switches models during work, **the handoff-after-repository-change study is the strongest alternative**. Keep either project centered on one measurable question.
