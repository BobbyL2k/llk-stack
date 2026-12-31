# Return reasoning separately by default

[`reasoning_default`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Is separate reasoning returned by default?

## Method

Ask for just the integer product of two small numbers derived from the trial seed. Use
the endpoint defaults. Require a nonempty separate reasoning field alongside the
correct answer.

## Decision

Every visible answer must equal the computed product. Require nonblank
`reasoning_content` or `reasoning`.

This measures exposed fields. It cannot reveal internal computation. The report
records the decoded field name and omits its contents.
