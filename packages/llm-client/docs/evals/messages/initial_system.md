# Read the initial system instruction

[`initial_system`](README.md) · [Verdict rules](../README.md#reading-the-results)

Is a label in the initial system instruction visible to the model?

## Method

Supply the only copy of the lookup label in a text part of the
top-level `system` array. The user asks for the label, or `NONE`
if absent.

## Decision

Require the label alone and no function calls. This tests visibility
without establishing authority over other instructions. The
[late system test](late_system.md) uses a separate message.
