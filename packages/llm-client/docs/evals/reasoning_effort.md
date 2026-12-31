# Switch reasoning with high and no_think

[`reasoning_effort`](README.md) · [Shared verdict rules](README.md#reading-the-results)

What reasoning output is observable for the `reasoning_effort` setting?

## Method

Ask for just the integer product of two small numbers derived from the trial seed.
Send the same problem with `reasoning_effort=high`, then `no_think`. Require a
separate reasoning field on the first answer and its absence on the second.

## Decision

Every visible answer must equal the computed product. The switch must change whether
nonblank `reasoning_content` or `reasoning` is present. An unchanged field state fails
the switch check.

This measures exposed fields. It cannot reveal internal computation. The report
records the decoded field name and omits its contents.
