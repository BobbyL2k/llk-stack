# Read a schema inside tool_search_output

[`search_visibility`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Does structured search output expose a previously undeclared function?

## Method

Replay a search call. Require `EMPTY` for an empty tool result, then require exact
function-name recall from a JSON array encoded as text. Send the same wrapped
definition only inside a `tool_search_output` part of the tool reply. Ask for the
discovered name alone.

## Decision

The structured reply must yield the exact opaque name without a call. A failed control
is inconclusive. Empty answers and returning the search function itself fail.

A name visible as text is weaker evidence than a callable schema. See
[search_call](search_call.md) for the invocation test.
