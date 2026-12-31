# Hide one of two definitions

[`deferred_tool`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can a caller hide one definition without losing the entire tool list?

## Method

Ask for the current inventory in three fresh sessions. Send A alone, A and B eagerly,
then both with `defer_loading=true` only on B. Chat Completions nests this in
`function`. Responses and Messages place it directly on the declaration. The question
contains neither generated name.

## Decision

Require A alone, then both names in either order. Require exactly A in
the final answer. Both names remaining visible fails. Dropping all names also fails. A
control mismatch is inconclusive.

This tests selective visibility. It does not prove that the deferred tool can be
loaded later or that the prefix length shrank.
