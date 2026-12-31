# Require a call despite a request for text

[`tool_choice_required`](README.md) · [Verdict rules](../README.md#reading-the-results)

Does forcing any tool override a request for plain text?

## Method

Declare one zero-argument function with an opaque name. Ask for
a fresh literal and explicitly forbid invocation. Confirm that the
normal request returns only that literal. Repeat with
`tool_choice: {"type":"any"}`.

## Decision

Require one completed call to the declared function with an empty
argument object. Text or multiple calls fail. If the unconstrained
request already invoked a tool, the result is inconclusive.
