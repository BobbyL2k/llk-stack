# Resume a real call with a synthetic result

[`tool_result`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the client complete a real tool turn and retrieve a result-only value?

## Method

Generate a single shipment lookup first. Reuse the same session, including its actual
call ID and any reasoning. Append a synthetic JSON result with a fresh code absent
from the earlier conversation. Generate once more.

## Decision

The first response must request the expected no-argument function or the result test
is inconclusive. The second must contain only the code and no calls.

This exercises the complete client replay path. No application function, inventory
service or other executor is invoked.
