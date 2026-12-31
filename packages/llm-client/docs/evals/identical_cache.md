# Reuse an identical request

[`identical_cache`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Does submitting exactly the same prompt twice yield a reported cache hit?

## Method

Use a fresh per-route label followed by 1,400 filler words and a short
acknowledgement. Fork before the final user message. Append exactly the same request
to both forks and require the same reference label from each.

## Decision

Require both expected answers and valid prompt and cached-token counts. The first
call must have less than half its prompt cached. The second cached count must exceed
the first by at least half the original prompt size. A smaller increase fails.
Missing or invalid counters, incorrect recall or an already warm control are
inconclusive.

The half-prompt threshold discounts small shared template fragments. This tests an
identical retry. It does not establish that the engine can reuse an arbitrary
partial prefix.
