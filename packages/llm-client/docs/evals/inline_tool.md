# Call a tool inside a late system message

[`inline_tool`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can a system message introduce a callable schema after an earlier exchange?

## Method

Append a definition after a user and assistant exchange. First render it in
request-wide tools. Then encode it only in a late `system` message's `tools` array
with no content. The user asks for parcel lookup without giving the generated name,
property or value.

## Decision

Both responses must contain exactly one structured call with the correct opaque name,
required argument and enum. A failed upfront control is inconclusive.

A successful endpoint may move the declaration internally. The test cannot confirm
true inline rendering or prefix reuse.
