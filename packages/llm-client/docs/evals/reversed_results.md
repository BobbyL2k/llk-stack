# Match reversed replies to their call IDs

[`reversed_results`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the model associate results with the right calls when the arrival order changes?

## Method

Submit synthetic red and blue lookups in one assistant turn. Responses uses
two `function_call` items and links each output by `call_id`. Messages places two
`tool_use` parts in one assistant turn and both `tool_result` parts in one user
turn, linked by `tool_use_id`. Each result contains
only its own opaque value. First verify red-then-blue delivery. Repeat with fresh
values and blue delivered first, preserving the call IDs.

## Decision

Both answers must give the red value, one space and the blue value. Failure in order
makes the reversal inconclusive. Echoing delivery order on the second request fails.

Success covers end-to-end association. The engine may reorder results before rendering
them.
