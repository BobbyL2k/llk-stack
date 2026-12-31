# Emit a structured call with an opaque name

[`tool_call`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the endpoint emit a machine-readable call to a declared function?

## Method

Declare a warehouse temperature function with an opaque name. Ask for the current
temperature and one invocation with no arguments. The request never names the
function and the client runs no handler.

## Decision

Require one structured function call with the exact name, an empty arguments object, a
nonblank ID and a `tool_calls` finish. A textual imitation fails.

This checks the function-call wire format. [tool_result](tool_result.md) checks the
follow-up turn.
