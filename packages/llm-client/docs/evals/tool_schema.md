# Use an opaque argument key and enum value

[`tool_schema`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Does the model use a function's input schema when choosing arguments?

## Method

Give the parcel function a generated name, a required opaque string property and a
single allowed enum value. The task mentions parcel lookup but contains none of those
three strings.

## Decision

Require one structured call to that function with exactly the generated key and value.
Missing, additional or incorrect arguments fail even if the name is right.
If all three strings appear in text without a structured call, the report
flags that distinction without storing the text.

An exact call demonstrates practical schema use on this request. It cannot prove
strict server-side validation of arbitrary input.

[Schema visibility](tool_schema_visibility.md) sends the same declaration in
a separate session. [The no_think variant](tool_schema_no_think.md) sends
the same Chat Completions request with a different reasoning setting.
Responses uses [reasoning.effort none](responses/tool_schema_none.md).
Messages uses [disabled thinking](messages/tool_schema_no_think.md). Compare all three
results to distinguish reading the schema from producing a usable structured call.
