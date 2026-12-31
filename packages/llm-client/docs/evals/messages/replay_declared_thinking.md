# Recall thinking with an unused tool declared

[`replay_declared_thinking`](README.md) · [Verdict rules](../README.md#reading-the-results)

Does merely declaring an unused tool affect recall of earlier thinking?

## Method

Use the same warehouse task as [text replay](replay_text_thinking.md).
Declare a stock lookup in all requests without invoking it. Give the
two controls a neutral thinking part, then put the target code only
in a synthetic thinking part with an empty signature.

## Decision

Require `UNKNOWN` without a code and the exact visible code in the
ordinary text control. The target must return just the thinking-only
code and no calls. A failed control is inconclusive. Compare the
no-tool and [tool-turn](replay_tool_thinking.md) cases separately.
