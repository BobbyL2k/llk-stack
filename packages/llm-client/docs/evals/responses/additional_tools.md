# Call a function in a later additional_tools item

[`additional_tools`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can a new definition become callable at its position in the item history?

## Method

After an initial user and assistant exchange, append an opaque parcel function and
ask for a lookup. Verify a call with the declaration in top-level `tools`. Repeat
with the definition exclusively in an `additional_tools` item with role `developer`
between that exchange and the request.

## Decision

Require exactly one completed call to the hidden function with its exact required
key and enum value. An unsuccessful upfront control is inconclusive. A pass shows
that the tool became callable, without establishing its internal placement. Compare
[mixed definitions](additional_tools_mixed.md) and [cache
reuse](first_tool_cache.md).
