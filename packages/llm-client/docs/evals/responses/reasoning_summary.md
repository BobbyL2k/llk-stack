# Switch from reasoning content to summary

[`reasoning_summary`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the endpoint move reasoning from content to the summary channel?

## Method

Ask for the exact product of two generated integers. First send
`reasoning.summary=none`. Repeat the same question with `auto`. Inspect the typed
arrays on the reasoning item.

## Decision

The control must answer correctly with only nonblank `reasoning.content`. Require
the same answer with only nonblank `reasoning.summary` on the target. Returning
both channels fails. This checks routing of material, with no claim about how it
was summarized.
