# Read the late system instruction

[`late_system`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Does an instruction sent as `system` after a completed turn reach the model?

## Method

Start with a user message and an assistant reply. Append a `system` instruction
containing the only copy of a generated lookup label. Ask for the label in the next
user message. The probe profile preserves the role and ledger position.

## Decision

Pass only if the final answer equals the label. A completed answer such as `NONE`
gives no positive evidence of visibility.

A server can translate the role or move the instruction while retaining the label.
This check establishes neither priority over a conflicting user request nor exact
template placement.
