# Read a client-expanded tool description

[Chat Completions](README.md) · [Responses](responses/README.md) · [Client policy](../TOOLS.md#client-side-tool-loading)

## Method

Replay a synthetic search call. Return only the lookup name, first with the definition eager, then with it hidden. Finally answer with a ToolReferenceResult. Only the expanded description contains the random token.

## Decision

Require the exact token with eager loading and exactly NONE when hidden. The expanded result passes only with the exact token and no call. This measures visibility independently of permission to call. A failed control is inconclusive.
