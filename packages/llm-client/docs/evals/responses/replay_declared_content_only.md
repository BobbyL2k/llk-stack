# Recall content without an empty summary with an unused tool declared

[`replay_declared_content_only`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the model recover a code provided only in a prior reasoning item?

## Method

Declare a stock function but make no call. Ask the assistant to assign a warehouse
code, then ask for it after its acknowledgement. Check an absent code and a
separate code in visible assistant text. Both controls keep a neutral reasoning
item in the same position.

Place a new synthetic code only in the preceding reasoning item. Send `content`
containing a `reasoning_text` part and omit the empty `summary` key. The three
field variants use the same codes per seed and trial.

## Decision

Require `UNKNOWN` in the negative control and correct visible-code recall in the
positive control. Either control failing is inconclusive. The target must return
the exact code alone without a call. An answer appearing only in reasoning fails.

Compare [content](replay_declared_content.md), [content without an empty
summary](replay_declared_content_only.md) and
[summary](replay_declared_summary.md).
