# Return a schema-only JSON key and value

[`response_schema`](README.md) · [Verdict rules](../README.md#reading-the-results)

Does the Responses route use a structured text format?

## Method

Set `text.format.type=json_schema`, `strict=true` and a schema that requires one
opaque key and a single allowed string value. The user only requests a conforming
JSON object. Both strings occur exclusively in `text.format.schema`.

## Decision

Parse the entire visible text. Require exactly the expected object and no calls.
Prose, invalid JSON and extra fields fail. This demonstrates the tested shape,
without establishing universal enforcement.
