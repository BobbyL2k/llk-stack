# Reuse the prefix while reading a client-expanded description

[Chat Completions](README.md) · [Responses](responses/README.md) · [Client policy](../TOOLS.md#client-side-tool-loading)

## Method

Start a fresh long prefix with only the search function. Require a real search call with empty arguments. Append the new definition and a reference answering that call. The client sends the definition in ordinary result text and leaves top-level tools unchanged. Ask for the random token found only in the expanded description. Require that exact text with no calls. This isolates prefix reuse even when the server limits which tools can be called.

## Decision

Compare the second cached count to the first input length. Require at least 1,024 initial tokens and at most 20% initially cached. At least 80% reuse passes and at most 20% fails. Intermediate values, missing or invalid counts, or a wrong search or token are inconclusive. A failed control is inconclusive.
