# Read a system instruction after a user turn

[`late_system`](README.md) · [Verdict rules](../README.md#reading-the-results)

Can a later system instruction supply a value at the end of a user turn?

## Method

Start a user and assistant exchange, ask for a lookup label, then append
a `role: system` message containing its only copy. This is a separate
entry in `messages`. The initial top-level `system` field is absent.

## Decision

Require just the label with no calls. An absent label or additional text
fails. A match establishes visibility. A route could still rewrite the
role, so this gives no evidence of instruction priority.
