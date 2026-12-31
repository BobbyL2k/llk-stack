# Read a schema inside tool_search_output

[`search_visibility`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can a client-executed search introduce a readable function name?

## Method

Use an ordinary synthetic search call to verify an empty result yields `EMPTY` and
a JSON schema supplied as text reveals a generated name. Then send a client
`tool_search_call` and matching `tool_search_output` with the declaration only in
its `tools` array. Ask for the discovered name.

## Decision

Both controls must pass. Require the exact discovered function name without a call.
Repeating search, returning `EMPTY` or copying a different name fails. The result
covers the whole client search exchange. See [invocation](search_call.md) for a
stronger check.
