# Reuse a long prefix when a real search loads a function

[`search_cache`](README.md) · [Verdict rules](../README.md#reading-the-results)

To investigate a miss, check [upfront placement](search_hoist_cache.md)
and [description duplication](search_schema_copies.md) separately.

Does a successful client search allow the model to use the new function and reuse
its earlier prefix?

## Method

Start the [real search exchange](search_result.md) after a fresh per-route label
and 1,400 filler words. Keep the top-level search declaration fixed. Append only
the returned output items and the matching `tool_search_output`. Request the next
step without another user message.

## Decision

Require the native client search with its hidden goal and exactly one matching
structured call to the discovered function. Missing behavioral evidence, missing
counters or an initial prompt already at least half cached are inconclusive.
Require a cached-token gain of at least half the initial prompt. A correct call
alone cannot establish cache reuse.
