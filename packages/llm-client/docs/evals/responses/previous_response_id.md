# Continue using only the previous response ID

[`previous_response_id`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can a response ID carry the conversation when the client withholds prior items?

## Method

First complete the [full replay control](item_replay.md). In a fresh session,
request `store=true` for the synthetic label and require `READY`. Then send only
the follow-up input plus the actual `previous_response_id`. The question contains
no label and the client never retries with history.

## Decision

Require the exact label without a call. A target HTTP 400 or 422 is a rejection. A
completed wrong answer misses the target. Control failure is inconclusive.
Receiving an ID alone proves nothing about storage.

This probe explicitly requests storage of synthetic data. The client and all other
probes default to `store=false`.
