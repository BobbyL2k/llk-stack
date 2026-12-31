# Force the backup function with tool_choice

[`tool_choice_named`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the native selector force the backup function?

## Method

First require the model to call the primary of two functions
with distinct generated names. Repeat the same request with
`tool_choice: {"type":"tool","name":"<backup>"}`, substituting the
backup name.

## Decision

Require exactly one completed backup call with an empty argument
object. A repeated primary call fails. If the primary control does
not succeed, the comparison is inconclusive.
