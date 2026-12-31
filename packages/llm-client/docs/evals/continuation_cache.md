# Reuse the previous turn after generation

[`continuation_cache`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the route reuse a turn after an actual generation and a new user message?

## Method

Use a fresh per-route label followed by 1,400 filler words and a short
acknowledgement. Have the live session generate `READY`. Keep its output, including
any reasoning. Append a user question asking for the original label and generate
again.

## Decision

Require both expected answers and valid prompt and cached-token counts. The first
call must have less than half its prompt cached. The second cached count must exceed
the first by at least half the original prompt size. A smaller increase fails.
Missing or invalid counters, incorrect recall or an already warm control are
inconclusive.

The half-prompt threshold discounts small shared template fragments. This tests
ordinary append-and-generate usage with no tools. It does not establish cache
behavior across a fork or a model change.
