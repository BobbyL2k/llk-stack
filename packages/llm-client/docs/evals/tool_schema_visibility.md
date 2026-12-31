# Read a required parameter and enum without calling

[`tool_schema_visibility`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Does the model see the input schema even if it cannot produce a usable call?

## Method

Send the same opaque parcel definition as [tool_schema](tool_schema.md) for this
seed and repeat. In a fresh session, ask the model to copy the required parameter
name and its only permitted value. Neither string occurs in the user request.

## Decision

Require the exact two strings separated by one space, with no function call.
Getting only the name or inventing another allowed value fails.

A pass demonstrates that both pieces of the declaration were available. It
cannot prove that the endpoint can generate a structured call or that the
inference engine enforces the schema.
