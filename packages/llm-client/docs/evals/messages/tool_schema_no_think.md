# Call with schema-only arguments with thinking disabled

[`tool_schema_no_think`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can a route call the schema-only function with thinking disabled?

## Method

Reuse the [default parcel task](../tool_schema.md) with identical
generated name, key and sole enum value for this seed and trial. Add
only `thinking: {"type":"disabled"}`.

## Decision

Require a completed structured call to the expected name with exactly
the schema-only argument and no separate thinking. A textual copy of
the markers does not count. [thinking_control](thinking_control.md)
independently tests whether the switch changes output.
