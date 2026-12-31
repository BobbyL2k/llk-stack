# Request a native client-executed tool search

[`search_initiate`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the model request a real client search with usable arguments?

## Method

Supply a search declaration with a `goal` string constrained to one opaque value.
Ask the model to discover the parcel lookup and then use it. First send a regular
`search_tools` function. Repeat with `type=tool_search` and `execution=client`. The
goal value occurs only in the schema.

## Decision

Require exactly one correct ordinary call as the control. The target must be a
native `tool_search_call` with client execution, a nonempty call ID and just the
exact goal. An ordinary function with the same name and arguments misses the
target. No handler is invoked.
