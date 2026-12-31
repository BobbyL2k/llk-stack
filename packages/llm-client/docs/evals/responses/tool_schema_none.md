# Call with schema-only arguments under reasoning.effort none

[`tool_schema_none`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the route return a usable structured function call with exposed reasoning
disabled?

## Method

Reuse the exact [parcel request](../tool_schema.md), including the hidden name,
argument and value. Set `reasoning.effort=none`. Only the flat function declaration
contains the three strings.

## Decision

Require one completed `function_call` with a nonblank `call_id`, exact name and
decoded argument object, and no nonempty reasoning channel. Plain text containing
all the strings still fails. Use [the paired reading
check](../tool_schema_visibility.md) to distinguish visibility from invocation.
