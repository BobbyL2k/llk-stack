# Keep an added tool hidden and reuse the fork

[`deferred_tool_cache`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can a client add a deferred declaration without exposing it or losing reuse?

## Method

First verify that two eager opaque function names can both be read in a
short, independent request. Next use a fresh [stock-only parent](stable_tool_cache.md).
Generate `READY`, fork, add the price definition with
`defer_loading=true` and request the label and available names. Responses
and Messages use a flat declaration. Chat Completions nests the flag under `function`.
Only the last two requests count toward the cache comparison.

## Decision

The answer must contain the exact label followed by only the stock name,
without calls. Returning both names fails even with a large cache hit. Other
recall failures, failed controls, invalid or absent counts, or an initial
prompt already at least half cached are inconclusive. Require an increase
in cached tokens of at least half the initial prompt size.

This tests the combined effect of [hiding a declaration](deferred_tool.md)
and retaining the prefix. An endpoint that discards the new definition can
also exhibit this behavior. Use [search visibility](search_visibility.md)
and [search invocation](search_call.md) to check discovery separately.
