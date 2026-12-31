# Return reasoning separately by default

[`reasoning_default`](README.md) · [Verdict rules](../README.md#reading-the-results)

Does the Messages response include separate thinking without a request setting?

## Method

Ask for the product of two small integers derived from the trial seed.
Supply no thinking option. Inspect native content block types separately
from visible text. Store only the channel name in the report.

## Decision

Require the product alone, no calls, and a nonblank `thinking` block,
a signed thinking block or a nonempty `redacted_thinking` block. The
result measures the exposed channel. A missing block cannot establish
the absence of internal reasoning.
