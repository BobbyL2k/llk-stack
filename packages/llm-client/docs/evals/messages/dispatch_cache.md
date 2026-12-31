# Reuse the prefix with an application-managed dispatcher

[`dispatch_cache`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can an application preserve the prefix when the route lacks native deferred loading?

## Method

Declare only search and a fixed `invoke_tool(name, arguments)` function
on both requests. Include a unique long prefix and require a real search
call. Return an ordinary text result containing a JSON lookup definition.
This is the first appearance of its opaque name, required key and token.
The dispatcher has no enum, defaults or list of candidate functions.

## Decision

Require one dispatcher call with a new ID and exactly the discovered
name and nested argument object. Apply the [long-prefix thresholds](README.md#measuring-prefix-reuse).
An incorrect nested invocation or missing counters is inconclusive.
A valid invocation and a clear miss is `not_observed`.

This tests an application convention. A pass says nothing about
`defer_loading` or `tool_reference`. No operation is executed. A real
application must allowlist the discovered name and validate its arguments
against the selected schema before dispatch.
