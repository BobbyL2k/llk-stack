# Limit a parallel request to a single call

[`parallel_tool_calls`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the route limit a request for two different functions to a single call?

## Method

Define two opaque warehouse lookups. Ask for both in one response and send
`parallel_tool_calls=true`. Repeat the identical request with the flag set to
`false`.

## Decision

First require both correct functions, no arguments and distinct call IDs. The
target must return exactly one of those functions with no arguments. Returning
neither, calling both or duplicating one fails. The probe runs no handlers.
