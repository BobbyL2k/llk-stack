# Call with schema-only arguments under no_think

[`tool_schema_no_think`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the route return a usable structured call with exposed reasoning disabled?

## Method

Reuse the exact [parcel call](tool_schema.md) prompt and definition for the same
seed and trial in a fresh session. Set only `reasoning_effort=no_think`.
The generated name, required parameter and enum value appear only in the definition.

## Decision

Require exactly one structured call with the expected name and argument object,
a `tool_calls` finish, and no nonblank decoded reasoning field. A response that
copies all three strings into text still fails. The report flags this case
without including the text.

Compare with [schema visibility](tool_schema_visibility.md) and the default
call to see which behavior changed. A pass alone cannot establish that the
flag caused a change. [Reasoning effort](reasoning_effort.md) tests a switch.
