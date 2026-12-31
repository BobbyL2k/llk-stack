# Reuse the prefix while loading a tool on the client

[Chat Completions](README.md) · [Responses](responses/README.md) · [Client policy](../TOOLS.md#client-side-tool-loading)

## Method

Start a fresh long prefix with only the search function. Require a real search call with empty arguments. Append the new definition and a reference answering that call. The client sends the definition in ordinary result text and leaves top-level tools unchanged. Require a fresh structured lookup with the exact random name, key and token.

## Decision

Compare the second cached count to the first input length. Require at least 1,024 initial tokens and at most 20% initially cached. At least 80% reuse passes and at most 20% fails. Intermediate values, missing or invalid counts, or either wrong call are inconclusive. A failed control is inconclusive.
