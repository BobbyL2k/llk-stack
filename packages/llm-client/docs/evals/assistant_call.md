# Read text and arguments from one assistant turn

[`assistant_call`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the model read ordinary text and function arguments from a replayed turn?

## Method

Append model text with a batch label, an adjacent ToolCall with a different parcel
code, then a neutral matching ToolResult. Chat Completions groups the text and
call in an assistant message. Responses sends consecutive `message` and
`function_call` items. Messages groups `text` and `tool_use` in the same
assistant content array. Ask for the label and argument in that order.

## Decision

Require the two original values separated by one space. Neither value appears in the
question or result. Losing either part or asking for a new call fails.

This tests replay of mixed content. The model need not generate mixed content itself.
