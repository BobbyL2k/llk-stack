# Read a hidden description only via a tool reference

[`reference_visibility`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can a reference reveal information that a plain result with the same name cannot?

## Method

Declare a search function and a parcel lookup. Only the lookup description
contains a generated access token. Replay a synthetic search call and ask
for that token, or `NONE` if missing. Run three fresh sessions.

| Definition | Search result | Expected answer |
| --- | --- | --- |
| Eager | Name as plain text | Token |
| Deferred | Same plain text | `NONE` |
| Deferred | A `tool_reference` containing only that name | Token |

## Decision

All answers must match exactly without a call. Either control failing makes
reference expansion inconclusive. Recovering the token from the second
request means the name alone sufficed on that route. A failed reference
after successful controls gives no evidence of loading. Compare the
[description cost](reference_cost.md) to locate early exposure.
