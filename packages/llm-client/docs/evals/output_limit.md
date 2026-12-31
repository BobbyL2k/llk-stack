# Honor a one-token output limit

[`output_limit`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Will the route stop at one token via Chat Completions or Messages `max_tokens` or
Responses `max_output_tokens`?

## Method

Fork a request to copy a fresh label and a line of color names. Require the full
line under the normal budget. Send the other fork with the smaller limit and compare
its finish reason, visible answer and completion-token count.

## Decision

Require a `length` finish, an incomplete copy and exactly 1 reported completion
token. A failed full copy or missing count on a truncated reply is inconclusive.
Returning a full line or reporting a different count fails.

Reasoning can consume the entire allowance. A server may apply a minimum budget.
Compare [the 24-token test](output_budget.md).
