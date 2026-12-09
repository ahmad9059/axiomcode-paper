"""Budget-constrained regression detection for coding-agent harnesses.

Artifact for the paper ``How Cheap Can a Harness Audit Be?''.

The package is organised as a pipeline:

``corpus``      build a replay corpus of real harness updates from archived runs
``policies``    task-selection policies that decide which tasks to pay for
``decision``    accept/reject/inconclusive gates and their error rates
``runner``      matched-budget simulation over the corpus
``analysis``    aggregation, bootstrap intervals, tables and figures

Nothing in this package calls a language model: it replays per-instance
outcomes that were produced by real agent runs and archived by the SWE-bench
maintainers.  See ``docs/methodology.md`` for why replay is the right design
for isolating the *evaluation* decision.
"""

__version__ = "1.0.0"
