# Recall reasoning_content from a tool turn

[`replay_tool_reasoning_content`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the model recover a synthetic code carried only by `assistant.reasoning_content`
across an assistant call and a synthetic stock result?

## Method

The result provides quantity 17 but no code. The request asks for the warehouse code
and quantity. Require `UNKNOWN 17` with no code and correct recall of a separate code
in ordinary assistant text. Put a new code only in a Thinking block, encoded as
`reasoning_content` on the prior assistant message.

Both controls carry a neutral Thinking block on the assistant call. The tested
field therefore exists in all three requests. Only the last request includes
the target code, and only in that field.

## Decision

Pass only if the visible response equals the new code followed by a space and `17`.
Failure of either control is inconclusive. Repeating the control value or returning
the code only in reasoning fails.

This probes replay under the endpoint defaults. The injected text is synthetic. A
negative result cannot identify which layer discarded or ignored the field.
