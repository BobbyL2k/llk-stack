# Declare and load a new tool after search with prefix reuse

[`reference_late_cache`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the harness wait for the search call before sending even the deferred schema?

## Method

Prime a long conversation with only an eager search function. Require
one real zero-argument search request. Append a new `ToolDefinition`
and a `ToolReferenceResult` for that call ID. The second request is
the first to contain the lookup, marked `defer_loading: true`. Its
name, key and access token were absent from the first request.

The [predeclared case](reference_cache.md) keeps the wire declarations
fixed across both calls. This case changes them on the loading turn.

## Decision

Require one structured call to the new lookup with a distinct ID, exact
key and access token, then apply the [long-prefix thresholds](README.md#measuring-prefix-reuse).
A correct invocation with a confirmed miss is `not_observed`. A failed
search, incorrect invocation or insufficient counters is inconclusive.
This case measures reuse with a changed catalog. It cannot establish
selective hiding before discovery.
The [continuation test](reference_continuation_cache.md) measures the
next turn separately, after the model has invoked the lookup.
