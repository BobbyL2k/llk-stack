# Switch reasoning with enable_thinking

[`reasoning_template`](README.md) · [Shared verdict rules](README.md#reading-the-results)

What reasoning output is observable for the `chat_template_kwargs.enable_thinking`
setting?

## Method

Ask for just the integer product of two small numbers derived from the trial seed. Set
`chat_template_kwargs.enable_thinking` to true and then false on the same problem.
Require separate reasoning only in the first answer.

## Decision

Every visible answer must equal the computed product. The switch must change whether
nonblank `reasoning_content` or `reasoning` is present. An unchanged field state fails
the switch check.

This measures exposed fields. It cannot reveal internal computation. The report
records the decoded field name and omits its contents.
