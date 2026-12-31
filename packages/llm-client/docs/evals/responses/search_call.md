# Call a function supplied via tool_search_output

[`search_call`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the model call an undeclared function supplied by a client search result?

## Method

Check a parcel lookup with a request-wide function and ordinary search history.
Then remove that definition, declare client tool search and supply a
`tool_search_call` and matching `tool_search_output`. Put the generated name,
argument key and only permitted value solely in the result.

## Decision

Require exactly one structured call matching all three hidden values. A second
search or prose fails. An unusable upfront control is inconclusive. This tests
using a supplied search exchange, without measuring the model's ability to
[initiate it](search_initiate.md).
