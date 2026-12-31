# Load only the selected definitions from a catalog

[`reference_selection`](README.md) · [Verdict rules](../README.md#reading-the-results)

Does resolving one reference accidentally expose the rest of the catalog?

## Method

Generate two lookup names and two unrelated labels. Each label occurs
only in its own function description. Ask for every available service
label after a synthetic search. Verify both labels are readable with
eager tools, then defer both and return the first reference alone, the
second alone, and finally both in reverse order in a single result.

## Decision

The eager answer must contain exactly the two labels or the control is
inconclusive. Each single reference must reveal only its own label.
The combined result must reveal both once each in either order. Calls,
extra text and seeing both labels on the first reference fail the check.
