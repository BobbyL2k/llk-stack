# Complete a call to a newly added function

[`additional_tool_result`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can a call made after late declaration be fulfilled using its real ID?

## Method

Start a session without tools and generate `READY`. Append one opaque lookup
definition as `additional_tools` and request a shipment lookup. Keep the generated
items. Return a fresh code in a `function_call_output` referring to the actual
`call_id`, then generate again.

## Decision

Require the initial acknowledgement and exactly one correct no-argument call as
controls. The final visible answer must be the code alone without another call. No
application function is executed.
