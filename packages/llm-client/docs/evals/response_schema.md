# Return a schema-only JSON key and value

[`response_schema`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Does a structured response schema affect the generated object?

## Method

Send `response_format.type=json_schema` with `strict=true`. The schema requires one
fresh property and one permitted string value. Neither occurs in any message. The user
asks for JSON matching the schema.

## Decision

Parse the entire visible answer as JSON. Pass only for the exact one-property object
with the expected key and string. Markdown fences, additional properties and prose
fail.

Success establishes a schema-shaped answer for this example. A black-box observation
cannot prove that the server uses constrained decoding or enforces every schema
keyword.
