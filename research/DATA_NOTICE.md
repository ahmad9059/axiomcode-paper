# Data notice

The MIT licence at the repository root covers the code written for this study.
It does not cover third-party data.

| Files | Derived from | Terms |
|---|---|---|
| `data/corpus*/outcomes.parquet`, `systems.csv`, `pairs.csv` | [`SWE-bench/experiments`](https://github.com/SWE-bench/experiments), commit `40f164d5b8f1d249bf95a6df8b74b577fd8e519d` | The archive has no licence file. Its README leaves each submission's data under the control of its producer. |
| `data/corpus*/tasks.csv` | SWE-bench Verified and Lite task lists, pinned in `README.md`, and prices recorded in the archive | See the dataset pages. |
| `data/results/*` | Computed by this study from the files above | Outcome patterns remain attributable to the archive. |

We redistribute only what the replay needs: resolved or unresolved outcomes,
system identifiers, model strings, dates and median task prices. No
trajectories, patches or logs are included. `make fetch` retrieves the raw
inputs from their original locations.

If you use these files, cite SWE-bench (Jimenez et al., ICLR 2024) and the
archive as well as this study. A submitter who wants an entry removed can open
an issue in the repository that hosts this artifact.
