# Switch reasoning with high and none

[`reasoning_effort`](README.md) · [Verdict rules](../README.md#reading-the-results)

Does the nested reasoning effort setting change the output channel?

## Method

Send the same generated multiplication twice. Set `reasoning.effort` to `high` and
then `none`. Inspect reasoning items and the visible answer in each completed
response.

## Decision

Both products must be exact. Require a nonempty reasoning channel under `high` and
no nonempty channel under `none`. This tests exposed output. It cannot determine
internal computation.
