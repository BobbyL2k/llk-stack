# Read the top-level instructions field

[`instructions`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can the model read the separate top-level instructions field?

## Method

Put a fresh reference label only in `instructions`. Send one user item asking for
the label or `NONE`. Neither the input array nor any tool definition contains the
answer.

## Decision

Require the exact visible label with no calls. Additional prose or `NONE` fails.
Compare [initial system input](../initial_system.md) to distinguish the two ways of
providing instructions. This does not measure priority.
