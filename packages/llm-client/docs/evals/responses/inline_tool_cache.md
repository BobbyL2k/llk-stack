# Expose a late additional_tools item and reuse the fork

[`inline_tool_cache`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can a fork use a newly declared tool while retaining the rendered prefix?

## Method

Start with one stock function, a fresh per-route label and 1,400 filler words.
Generate `READY` and fork with the original output intact. Append a price function
in an `additional_tools` developer item. Keep the top-level list unchanged and ask
for the label and all visible names.

## Decision

Require the label followed by both opaque names in either order and no calls.
Missing names, unavailable counters or an initial prompt already at least half
cached are inconclusive. Require a gain in cached tokens of at least half the
original prompt. Compare [expanding the upfront list](../expanded_tool_cache.md)
and [adding the first function](first_tool_cache.md).
