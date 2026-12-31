# Keep the referenced function out of the original prefix

[`reference_prefix_cache`](README.md) · [Verdict rules](../README.md#reading-the-results)

Which eager tool list produces the same cached prefix as a loaded reference?

## Method

Run five independently marked prime and follow-up pairs, with thinking
disabled. Each prime must answer only `READY`. Rebuild that visible
history, excluding any generated reasoning. Every follow-up includes
the same synthetic search and must call the parcel function with an
opaque key and a token found only in its description. The decoy
changes the description while preserving the name and schema.

| Case | Lookup in prime | Lookup in follow-up | Expected for late loading |
| --- | --- | --- | --- |
| stable | Exact eager | Eager, plain name result | Hit |
| changed | Decoy eager | Eager, plain name result | Miss |
| absent | Absent | Deferred, referenced | Hit |
| decoy | Decoy eager | Deferred, referenced | Miss |
| match | Exact eager | Deferred, referenced | Miss |

## Decision

Apply the [long-prefix thresholds](README.md#measuring-prefix-reuse).
Require both calibration controls and correct new calls. Among the
last three pairs, only an absent-definition hit supports late loading.
Only an exact-match hit gives `not_observed`, consistent with an eager
prefix. A decoy hit, no clear distinction or missing data is inconclusive.

This measures prefix equivalence on the route. Cross-check the
[description cost](reference_cost.md) and [real search](reference_cache.md).
The [Responses test](../responses/search_hoist_cache.md) scores the
opposite hypothesis.
