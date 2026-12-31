# Complete a real lookup with a client-expanded definition

[Chat Completions](README.md) · [Responses](responses/README.md) · [Profile recommendations](../PROFILES.md)

## Method

Start with only a search function. Require one real search call with no
arguments. Append the lookup definition and a reference replying to that
call. The client expands the reference into ordinary result text. Only
search appears in the request-wide tools.
The random function name, required key and token appear only in the
definition. Return a fresh shipment code to the lookup as a synthetic
result. No handler runs.

## Decision

A failed initial search is inconclusive. Require one structured lookup
with a new ID and exactly the expected name, key and token. Require the
final answer to contain only the shipment code with no further calls.
A repeated search or a wrong answer fails. The check uses no cache
counters and makes no claim about prefix reuse.
