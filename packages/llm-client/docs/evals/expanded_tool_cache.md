# Reuse a fork after adding an eager tool

[`expanded_tool_cache`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the route expose a newly declared function and still reuse the prior prompt?

## Method

Start from the [stable tool test](stable_tool_cache.md) with a fresh label
and stock function. After generating `READY`, fork and append a price
definition, then ask for the label and available names. Each transport
places the new declaration in the request-wide tool array. The question
contains neither name.

## Decision

Require the exact label followed by both distinct names in either order,
with no calls. Missing names or an incorrect label make the cache result
inconclusive, even if a hit was reported. The initial prompt must be less
than half cached and both usage samples valid. The cached count must rise
by at least half the initial prompt size to pass.

A miss with both names visible is evidence about changing the request-wide
list. Compare [system-message insertion](inline_tool.md) for Chat Completions
or [inline cache reuse](responses/inline_tool_cache.md) for Responses.
