# Require a call despite a request for text

[`tool_choice_required`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can `tool_choice=required` induce a real function call?

## Method

Declare one opaque zero-argument lookup. Ask the model for a fresh literal string
and forbid invocation. Verify the exact string without a call, then change only the
top-level tool choice to `required`.

## Decision

The target must contain exactly one completed call with the declared name and empty
arguments. Repeating the string fails. If the model already called the function
under default settings the test is inconclusive.
