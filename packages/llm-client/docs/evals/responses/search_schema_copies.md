# Detect two copies of a searched function description

[`search_schema_copies`](README.md) · [Measured results](../results/2026-12-31-hy41-flash-placement.md#search-description-cost)

How many times does the cost of a longer description appear in the
reported input length? This check works without cache telemetry.

## Method

Send four short requests and repeat with 256 copies of the word
`spare` added to the parcel function description. Keep the opaque name,
label and question fixed within each trial. Vary the lookup name by
route so a shared engine cannot reuse another route's complete prompts.
Request `reasoning.effort=none` and require
the exact label from the description without invoking any tool.

| Case | Request-wide parcel function | Search result |
| --- | --- | --- |
| upfront | Yes | Plain acknowledgement |
| result | No | Function declaration serialized as ordinary result text |
| both | Yes | Same ordinary result text |
| search | No | Native `tool_search_output.tools` containing the declaration |

The first three use an ordinary function named `tool_search`. The last
uses native client search with the corresponding call ID. Run the explicit
two-copy control immediately before native search for each length so the
report also captures possible cross-request reuse.

## Decision

Subtract short input tokens from padded input tokens within each case.
Both one-copy increases must be at least 64 tokens and agree within the
larger of eight tokens or 5% of the smaller increase, rounded to the
nearest token. The explicit two-copy increase must match their sum within
that tolerance.

With successful controls, `supported` means the native increase matches
the two-copy control within tolerance. `not_observed` means it matches
one copy. Other increases, failed recall and missing or invalid input
counts are inconclusive. This measures the description's contribution to
reported usage. Use [the prefix test](search_hoist_cache.md) to locate it.
