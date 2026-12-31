# Call a client-expanded tool

[Chat Completions](README.md) · [Responses](responses/README.md) · [Client policy](../TOOLS.md#client-side-tool-loading)

## Method

Replay a search call and ask for a parcel lookup. The eager control returns just the lookup name. The test hides its definition from top-level tools and expands a reference in the result. Randomize the function name, argument key and value.

## Decision

Require one structured call with a fresh ID, the exact name and exactly the required key and token. Text, a second search or wrong arguments fail. No handler runs. A failed control is inconclusive.
