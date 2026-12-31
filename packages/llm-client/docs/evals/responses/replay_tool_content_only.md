# Recall content without an empty summary from a tool turn

[`replay_tool_content_only`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the model recover a code provided only in a prior reasoning item?

## Method

Replay a stock function call and a matching `function_call_output` with quantity
17. Ask for the warehouse code from before the call followed by that quantity.
Check an absent code and a separate code in visible assistant text. Both controls
keep a neutral reasoning item in the same position.

Place a new synthetic code only in the preceding reasoning item. Send `content`
containing a `reasoning_text` part and omit the empty `summary` key. The three
field variants use the same codes per seed and trial.

## Decision

Require `UNKNOWN 17` in the negative control and correct visible-code recall in the
positive control. Either control failing is inconclusive. The target must return
the exact code followed by a space and `17` without a call. An answer appearing
only in reasoning fails.

Compare [content](replay_tool_content.md), [content without an empty
summary](replay_tool_content_only.md) and [summary](replay_tool_summary.md).
