# Reuse the loaded definition after returning a lookup result

[`reference_continuation_cache`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the next turn reuse the expanded prompt even if loading the tool
changed the initial prefix?

## Method

Request disabled thinking. Start with a short prompt and a single search
tool. Require one real search call. Declare a deferred lookup with a
route-specific name and an opaque token at the end of the description.
Return a reference using the actual search ID. The model must call the
lookup once with a new ID and the exact hidden key and token.

Pad the description with `spare` repeated four times the sum of the
reported search input and output tokens, bounded to 1,400–4,096 copies.
Treat an unavailable count as zero for sizing only. The goal is to
make the new span large enough to distinguish it from a long template
or generated search turn. The observed counters determine the verdict.

Append a fresh shipment code as the lookup result. Require the exact
code as the final answer. The report compares the lookup request with
the final answer request. [Loading-turn reuse](reference_late_cache.md)
is a separate measurement.

## Decision

The lookup prompt must grow by at least 1,024 tokens. The original
search prompt can account for at most 20% of its size. This prevents
reuse of the original search alone from passing the test.

Apply the [long-prefix thresholds](README.md#measuring-prefix-reuse)
to the lookup and final answer. A cold lookup followed by at least 80%
reuse passes. At most 20% reuse with an exact answer gives `not_observed`.
Intermediate counts, insufficient growth, missing counters, a warm
lookup or a failed prerequisite leave the measurement inconclusive.
A pass can coexist with an initial discovery miss. It cannot tell where
the expanded definition was placed.
