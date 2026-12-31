# Prevent a requested call with tool_choice

[`tool_choice_none`](README.md) · [Verdict rules](../README.md#reading-the-results)

Does the native tool choice prevent a requested call?

## Method

Declare two opaque functions described as primary and backup.
Ask the model to use the primary, providing a fresh fallback string
if calls are unavailable. Confirm a primary call first. Repeat with
`tool_choice: {"type":"none"}`.

## Decision

Require the exact fallback alone and zero calls. An alternative
text answer fails the request even when no tool was used. A failed
primary control is inconclusive.
