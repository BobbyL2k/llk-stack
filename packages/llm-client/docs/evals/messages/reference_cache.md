# Load a deferred tool on a real search and reuse the prefix

[`reference_cache`](README.md) · [Verdict rules](../README.md#reading-the-results)

Does the model use a previously hidden definition and read the cache on that same generation?

## Method

Verify both eager names, then only the search name with the lookup
deferred. Keep the same two declarations for a fresh, long conversation.
Add a route-specific marker, 1,400 filler words and a synthetic
acknowledgement. Ask the model to search first, then call the result.
Save the initial prompt size and cached count from its real search call.

Replay that assistant turn. The only addition is a user `tool_result`
containing a `tool_reference` for the lookup. The required argument key
appears only in its schema. Its value occurs only in its description.

## Decision

Require one correct lookup with a fresh call ID and the exact argument
object. Apply the [long-prefix thresholds](README.md#measuring-prefix-reuse)
on this response. The hidden-name check must also pass. A wrong lookup,
failed search control or missing counters cannot establish reuse.
A confirmed miss with a valid lookup is `not_observed`.

This ends at the lookup call. [reference_result](reference_result.md)
tests completion. [reference_prefix_cache](reference_prefix_cache.md)
checks which definition was present at the start.
