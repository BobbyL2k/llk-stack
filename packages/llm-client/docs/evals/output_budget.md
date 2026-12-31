# Honor a 24-token output limit

[`output_budget`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Will the route stop at 24 tokens via Chat Completions or Messages `max_tokens` or
Responses `max_output_tokens`?

## Method

Fork a request to copy a fresh label and a line of color names. Require the full
line under the normal budget. Send the other fork with the smaller limit and compare
its finish reason, visible answer and completion-token count.

## Decision

Require a `length` finish, an incomplete copy and exactly 24 reported completion
tokens. A failed full copy or missing count on a truncated reply is inconclusive.
Returning a full line or reporting a different count fails.

This separates ordinary truncation from support for a [single
token](output_limit.md). The two numbers alone do not identify the exact minimum.
