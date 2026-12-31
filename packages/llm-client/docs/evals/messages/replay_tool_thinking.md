# Recall thinking from a tool turn

[`replay_tool_thinking`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can a synthetic thinking part survive the tool call and result boundary?

## Method

Ask for the pre-lookup warehouse code and stock level. Replay an
assistant `tool_use` and its linked user `tool_result` reporting 17
units. Try no code, an ordinary assistant text code, then a different
code present only in the assistant thinking part before the call.
Every history includes a synthetic thinking part with an empty signature.

## Decision

Require `UNKNOWN 17` and then the visible code followed by ` 17` in
the controls. Require the thinking-only code followed by ` 17` in
the target, with no further calls. A failed control makes the result
inconclusive. A rejection can reflect signature validation.
