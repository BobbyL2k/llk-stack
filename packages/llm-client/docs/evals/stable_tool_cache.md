# Reuse a fork with the same tools

[`stable_tool_cache`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can a real session branch reuse its previous prompt when the tool list stays fixed?

## Method

Declare a stock function with an opaque name. Give the model a fresh reference
label, 1,400 filler words and a short acknowledgement in the history. Generate
`READY`, fork the session with that answer intact and ask the branch to return
the label and all available function names. The question supplies neither.

## Decision

Require `READY` followed by the exact label and stock name, without calls.
If either answer is wrong, counters are unavailable or invalid, or at least
half the first prompt was already cached, the result is inconclusive. Otherwise
require an increase in cached tokens of at least half the first prompt size.

Compare with the [eager addition](expanded_tool_cache.md) and
[deferred addition](deferred_tool_cache.md). Each uses a fresh parent so
one branch cannot satisfy the next test by repeating the same request.
