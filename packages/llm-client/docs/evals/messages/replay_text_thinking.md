# Recall thinking from a text turn

[`replay_text_thinking`](README.md) · [Verdict rules](../README.md#reading-the-results)

Does a synthetic thinking block from an earlier text turn remain visible?

## Method

Request a warehouse code, supply an assistant turn, then ask for the
code alone. Check a history with no code and a history with the code
in ordinary assistant text. In the target, put a new code only in a
`thinking` part followed by a neutral acknowledgement. No tools are
declared. The synthetic signature is empty.

## Decision

Require `UNKNOWN` and the ordinary text code in the controls. Require
the exact injected code alone without calls in the target. Missing
controls make the test inconclusive. Signed-block validation may
reject this synthetic history. No generated thinking is inspected for
the code.
