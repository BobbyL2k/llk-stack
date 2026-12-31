# Preserve argument types on a client-expanded call

[Chat Completions](README.md) · [Responses](responses/README.md) · [Client policy](../TOOLS.md#client-side-tool-loading)

## Method

Compare an eager lookup with a client-expanded lookup after a synthetic search. In addition to a random key and token, request integer 7, boolean true and the three-character string 007. Specify each type in the schema.

## Decision

Both calls must match the exact function, keys, values and JSON types and use an ID distinct from the search. In particular, 1 cannot substitute for true. A mismatch on the expanded call fails. A failed control is inconclusive.
