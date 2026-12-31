# Request two distinct calls in one response

[`parallel_calls`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can one generation request two different functions?

## Method

Declare temperature and humidity lookups with opaque names and no arguments. Ask for
both measurements in the same response, without naming either function.

## Decision

Require a `tool_calls` finish, exactly two structured calls, distinct nonblank IDs,
both declared names and empty argument objects. Call order is free.

This probes batching of requests. It does not measure concurrent execution or depend
on the optional tool-call index.
