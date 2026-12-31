# Force the backup function with tool_choice

[`tool_choice_named`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can an explicit request select a different tool than normal prompting would?

## Method

Declare a primary and backup function with opaque names. Ask for the primary. Confirm
a primary call under normal settings, then select the backup through
`tool_choice.function.name` on Chat Completions or `tool_choice.name` on
Responses. Keep the ledger unchanged.

## Decision

The second answer must contain exactly one valid backup call with empty arguments. A
repeated primary call fails. If the primary control did not work, selection is
inconclusive.

The contrast checks that the selector changes behavior, even when the server accepts
unknown options silently.
