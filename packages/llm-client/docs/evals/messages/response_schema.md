# Return a schema-only JSON key and value

[`response_schema`](README.md) · [Verdict rules](../README.md#reading-the-results)

Does a schema supplied in the Messages output configuration affect the answer?

## Method

Set `output_config.format.type` to `json_schema`. Give the schema one
required property with an opaque name, a single allowed string and no
extra properties. Ask for a compliant JSON object. Neither marker
appears in the user message.

## Decision

Parse the visible answer as JSON. Require precisely the expected one-key
object and no calls. Invalid JSON or any different object fails. This
tests useful schema transmission, without distinguishing constrained
decoding from model adherence.
