# Expose the first function late and reuse the fork

[`first_tool_cache`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can a branch introduce its first tool in an input item while retaining the cached
prefix?

## Method

Send a per-route label and 1,400 filler words without tools. Generate `READY`.
Fork, append a price definition as a developer `additional_tools` item, then ask
for the label and all available names. Neither request includes top-level `tools`.

## Decision

Require the exact label followed by just the new opaque name and no calls. Missing
names, missing counters or an initial prompt already at least half cached are
inconclusive. Require a cached-token gain of at least half the original prompt.
Compare [an existing stock function](inline_tool_cache.md) and [the functional
controls](additional_tools_mixed.md).
