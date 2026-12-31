# Recover both hidden tool names

[`tool_names`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Are multiple function names visible to the model?

## Method

Supply two tools with opaque names only under `tools[].function.name` on Chat
Completions or `tools[].name` on Responses and Messages. Ask for a
comma-separated inventory without calling any function. Tool descriptions and messages
contain neither name.

## Decision

Require both exact names once each, in either order. Trim whitespace around entries.
Extra names, omissions, duplicate names and structured calls fail.

This isolates visibility. See [tool_order](tool_order.md) for ordering and
[tool_call](tool_call.md) for execution requests.
