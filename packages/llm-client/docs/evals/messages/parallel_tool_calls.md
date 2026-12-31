# Limit a parallel request to a single call

[`parallel_tool_calls`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the route limit a successful parallel request to one call?

## Method

Ask for warehouse temperature and humidity in one response. Send
`tool_choice.type=auto` with `disable_parallel_tool_use=false`.
Repeat the same two definitions and question with that flag set to
`true`.

## Decision

Require one call to each named function with distinct IDs and no
arguments in the control. Require exactly one of those two calls with
no arguments in the target. No calls, duplicate calls and two calls
all fail the target. Neither function runs.
