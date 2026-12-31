# Switch thinking on and off

[`thinking_control`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can a caller switch the separate thinking channel on and off?

## Method

Ask the same small multiplication question twice. Request
`thinking: {"type":"enabled","budget_tokens":1024}`, then
`thinking: {"type":"disabled"}`. Use an output budget greater than
1,024 tokens on routes that enforce the budget relationship.

## Decision

Both visible answers must equal the product without calls. Require
[separate thinking](reasoning_default.md) on the first answer and none
on the second. This tests the channel switch. It does not measure exact
budget enforcement or infer what the model did internally.
