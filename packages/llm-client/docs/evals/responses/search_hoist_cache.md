# Detect a searched function in the upfront prefix

[`search_hoist_cache`](README.md) · [Measured results](../results/2026-12-31-hy41-flash-placement.md#search-prefix-comparison)

Does a function first supplied in a later `tool_search_output` change the
rendered prefix as if the client had declared it before the conversation?
The [ordinary search cache check](search_cache.md) measures a miss but
cannot identify the cause.

## Method

Run five pairs of requests. Each pair has a unique per-route marker near
the start of 1,400 filler words. The first request primes that prefix
and must return exactly `READY`. The follow-up uses a new client session
with the same history and a literal assistant acknowledgement. No
generated reasoning can leak the function name or arguments.

Each request includes a client search tool. The controls declare the
parcel function upfront in the follow-up. In the last three follow-ups
only the synthetic search result supplies it. The decoy changes just
the description, keeping the name and parameter schema identical.

| Case | Parcel definition in prime | Parcel definition in follow-up | Expected reuse if hoisted |
| --- | --- | --- | --- |
| stable | Exact | Upfront | Hit |
| changed | Decoy | Upfront | Miss |
| absent | Absent | Search result only | Miss |
| decoy | Decoy | Search result only | Miss |
| match | Exact | Search result only | Hit |

Request `reasoning.effort=none`. Every follow-up must produce one
structured call with the hidden function name, argument key and sole enum
value. The [real search loop](search_result.md) tests who made the call.
Here the search history is fixed to isolate where the definition lands.

## Decision

Require a prime of at least 1,024 input tokens, at most 20% already cached,
and valid counters. A hit reuses at least 80% of the prime's input length.
A miss reuses at most 20%. Intermediate readings are inconclusive.

After the first two controls pass, `supported` requires a hit **only**
in the exact-match search case. A hit only when the definition was absent
gives `not_observed`, consistent with keeping the original prefix. A
decoy hit, indiscriminate hits or misses, missing evidence, or an
incorrect call is inconclusive. An explicit target rejection follows
the [shared rules](../README.md#reading-the-results).

This tests whether the server treats the definition as part of the
prefix. Cache keys can also include metadata. Compare the independent
[description cost](search_schema_copies.md) before inferring duplication.
