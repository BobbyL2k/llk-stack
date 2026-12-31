# Recall a prior user message

[`history_user`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the model retrieve information from an earlier user turn?

## Method

A prior user message contains the only copy of the label. The assistant acknowledges
it without quoting it. The final user request asks for the label alone, or `NONE` when
absent.

## Decision

Pass only on an exact copy of the label. Returning `NONE`, another value or extra
prose fails the check.

Success establishes visibility of the earlier user text. It cannot distinguish
lossless replay from a transformation that retains the label.
