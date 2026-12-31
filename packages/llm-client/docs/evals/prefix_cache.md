# Reuse a long prefix after the suffix changes

[`prefix_cache`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Does a shared prefix yield a reported cache hit when only the final character
changes?

## Method

Use a fresh per-route label followed by 1,400 filler words and a short
acknowledgement. Fork before the final user message. Request the reference label in
both forks. The last character changes from A to B.

## Decision

Require both expected answers and valid prompt and cached-token counts. The first
call must have less than half its prompt cached. The second cached count must exceed
the first by at least half the original prompt size. A smaller increase fails.
Missing or invalid counters, incorrect recall or an already warm control are
inconclusive.

The half-prompt threshold discounts small shared template fragments. Compare
[identical requests](identical_cache.md) and [continuations](continuation_cache.md)
before drawing conclusions about reuse.
