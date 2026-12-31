# Read a marker only in the description

[`tool_description`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Does the model receive information specific to the description field?

## Method

Declare a lookup function with a generated service label only in
`tools[].function.description` on Chat Completions or `tools[].description`
on Responses and Messages. Ask for the service label without calling the tool.

## Decision

Require exactly the label and no tool call. Echoing the tool name or returning generic
prose fails.

This can expose routes that retain names but strip descriptions. A failed answer alone
does not prove stripping.
