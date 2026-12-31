# Continue by replaying output items

[`item_replay`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the session continue when the server stores no prior response?

## Method

With `store=false`, supply a fresh label and ask for `READY`. Append a question
asking for the original label. On the second request the client sends the original
input, all returned items in their original order and the new question.

## Decision

The first answer must be exactly `READY`. Otherwise the result is inconclusive.
Require just the label on the second turn. A pass establishes continuity through
full replay. It does not show that every intermediate reasoning item affected the
answer.
