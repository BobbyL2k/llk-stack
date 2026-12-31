# Prevent a requested call with tool_choice

[`tool_choice_none`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the caller suppress a requested tool call?

## Method

Ask for the primary function, with a fresh fallback string if calling is unavailable.
Confirm a valid primary call first. Send the same ledger with `tool_choice=none`.

## Decision

Require only the fallback string and zero calls. Empty output is insufficient. Failure
to request the primary under normal settings is inconclusive.

This measures the visible effect of disabling calls while leaving the request
definitions intact. If the step fails with `stop` and zero calls, the model
missed the exact fallback. That outcome alone does not show that a call
escaped the restriction.
