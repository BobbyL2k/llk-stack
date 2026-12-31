# Follow both declaration orders

[`tool_order`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the model report the declaration order rather than always sorting tools?

## Method

Declare two opaque functions in reverse alphabetical order, then repeat with the same
declarations swapped. The question asks for names in declaration order without
revealing them.

## Decision

Each answer must be exactly the submitted pair joined by a comma, ignoring surrounding whitespace. A
fixed alphabetical list cannot pass both requests.

This measures observable order. It cannot prove the exact rendered token sequence or
the model's tool-selection priority.
