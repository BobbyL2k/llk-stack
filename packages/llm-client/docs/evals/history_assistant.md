# Recall a prior assistant message

[`history_assistant`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the model retrieve information from an earlier assistant turn?

## Method

The user begins a lookup. The only copy of the label appears in the assistant's reply.
The final user request asks for the label alone, or `NONE` when absent.

## Decision

Pass only on an exact copy of the label. Returning `NONE`, another value or extra
prose fails the check.

Success establishes visibility of the earlier assistant text. It cannot distinguish
lossless replay from a transformation that retains the label.
