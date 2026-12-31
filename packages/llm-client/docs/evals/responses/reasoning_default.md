# Return reasoning separately by default

[`reasoning_default`](README.md) · [Verdict rules](../README.md#reading-the-results)

Does an ordinary Responses request expose separate reasoning material?

## Method

Ask for the product of two generated integers and leave `reasoning` unset. Inspect
the returned reasoning items separately from the assistant messages.

## Decision

Require the exact product without calls and a nonempty `content`, `summary` or
`encrypted_content` field on a reasoning item. An empty item or a token count alone
is insufficient. Reports include channel names, never their contents.
