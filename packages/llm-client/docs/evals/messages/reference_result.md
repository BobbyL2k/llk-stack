# Complete a real lookup via a tool reference

[`reference_result`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the caller discover a tool, invoke it and resume with its result?

## Method

Check that both function names are visible when eager and only search
is visible with the lookup deferred. Start a fresh session with that
same deferred declaration. Require a real zero-argument search call.
Use its returned ID to append a [tool reference](../../PROVIDERS.md#messages).
The lookup has an opaque name, a required opaque string key and an access
token **only in the description**. Its schema contains no enum or default.

Answer the resulting lookup call by its own ID with a fresh shipment code
absent from the earlier requests. No real functions execute.

## Decision

Require one correctly named search, one lookup with a different ID and
the exact key and token, then just the shipment code. Extra calls or
textual imitations fail. An eager-inventory or search control failure is
inconclusive. Early visibility of the deferred name fails the target
before any references are sent. The [cache check](reference_cache.md)
measures the loading turn independently.
