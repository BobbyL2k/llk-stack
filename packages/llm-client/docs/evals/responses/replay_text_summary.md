# Recall summary from a text turn

[`replay_text_summary`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the model recover a code provided only in a prior reasoning item?

## Method

Send no tools. Ask the assistant to assign a warehouse code, then ask for that
assignment after its acknowledgement. Check an absent code and a separate code in
visible assistant text. The controls use ordinary text turns without reasoning.

Place a new synthetic code only in the preceding reasoning item. Send `summary`
containing a `summary_text` part and omit `content`. The three field variants use
the same codes per seed and trial.

## Decision

Require `UNKNOWN` in the negative control and correct visible-code recall in the
positive control. Either control failing is inconclusive. The target must return
the exact code alone without a call. An answer appearing only in reasoning fails.

Compare [content](replay_text_content.md), [content without an empty
summary](replay_text_content_only.md) and [summary](replay_text_summary.md).
