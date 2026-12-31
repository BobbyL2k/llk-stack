# Complete a real lookup first declared after search

[Messages](README.md) · [Profile recommendations](../../PROFILES.md)

## Method

Start with only a search function. Require one real search call with no
arguments. Append the lookup definition and a reference replying to that
call. The Messages profile marks the new definition as deferred and sends
its random name in a native tool reference. Only the definition contains
the required key and token. Return a fresh shipment code as a synthetic
result. No handler runs.

## Decision

A failed initial search is inconclusive. Require one structured lookup
with a new ID and exactly the expected name, key and token. Require the
final answer to contain only the shipment code with no further calls.
A repeated search or a wrong answer fails. The check uses no cache
counters and makes no claim about prefix reuse.
