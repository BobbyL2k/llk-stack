# Pay for a single definition only after loading it

[`reference_cost`](README.md) · [Verdict rules](../README.md#reading-the-results)

How many copies of the description contribute to the prompt before and after loading?

## Method

Disable thinking. Send a short description and then one with 256 extra
copies of `spare`. For each length test an eager declaration, a deferred
one with a plain name result, and the same deferred one with a structured
reference. Every case asks for an opaque token in the description or
`NONE` if missing. The ordinary result and reference contain only the name.
Use one lookup name across all six requests and a different name on each
route to avoid warming the next route on a shared engine.

Use total input, including cache reads and writes. Subtract short from
padded input within each case. A revealed token in the hidden case is
recorded as exposure and the measurement continues so its cost is visible.

## Decision

Both eager and loaded answers must equal the token. The hidden answer
must equal `NONE` at both lengths to pass. Require at least 64 tokens
of eager growth, zero hidden growth and loaded growth within eight
tokens or 5% of the eager growth, whichever is greater. Missing input
counts or failed eager controls are inconclusive. Early exposure or
divergent growth fails. This measures marginal description cost. The
[placement test](reference_prefix_cache.md) isolates the prefix.
