# EVAL-101 — Preserve results when a single evaluation case fails

**Type:** Bug · **Priority:** High · **Timebox:** 2–3 hours

## Background

A customer submits an evaluation dataset with several cases. If a provider
cannot evaluate just one case, the current run can terminate early and the
customer loses the remaining evaluations. This makes long runs unnecessarily
unreliable. They want to see both their usable scores and the cases that failed.

## Acceptance criteria

1. A provider failure for one case does not prevent later cases in the same
   run from being evaluated.
2. Successful cases retain their normal score and reasoning. A failed case
   has an identifiable result with its case ID, no score, and an actionable,
   safe error message.
3. A run with all successful cases ends as `completed`; a mix of successful
   and failed cases ends as `completed_with_errors`; a run with no successful
   cases ends as `failed`.
4. The existing status and results HTTP endpoints expose the outcome without
   changing their response shapes unnecessarily.
5. Unexpected internal failures (for example, database errors) are not
   silently treated as ordinary provider failures or reported as successful runs.
6. Add appropriate automated regression coverage, including a failure
   between two successful cases and an all-failed run. Existing tests must
   still pass.

## Reproduction

Start the API and worker as described in the README, setting
`FAKE_FAILURE_CASES=case-2` in the worker environment. Register
`examples/dataset.json` and submit a semantic correctness run. Poll the run
and retrieve its results. Compare actual behavior with the criteria.

## Scope

Do not implement retries, pagination, new providers, a new queue, or broad
architecture refactoring in this ticket. Ask the product owner if a requirement
is ambiguous. The fake provider is sufficient; no API key is required.

## Submission

Create a branch named `fix/eval-101-partial-failures` (or use your preferred
branch naming convention), commit the change, and submit your repository or
diff with a PR description covering what changed, why, and what you tested.
Mention known trade-offs and any incomplete criteria honestly.
