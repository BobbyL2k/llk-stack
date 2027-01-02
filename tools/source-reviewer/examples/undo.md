# What does Undo put back?

Imagine reading three lines. The first already has a checkmark. You press
**R**, which marks the other two, then **U**. Which checkmarks should remain?

Start with [the test setup](tools/source-reviewer/test_server.py#L1176-L1187).
It puts one mark and one comment in place before recording the new decision.
Keep those two pieces of state in mind.

## Save the smallest possible decision

[The writer](tools/source-reviewer/decisions.py#L76-L91) updates the marks
and saves an action in the same transaction. Look at the two kinds of
location in that action. The displayed file and line help you find the
decision. The **origins** determine what it can undo.

Follow [the compact representation](tools/source-reviewer/decisions.py#L50-L61).
The key includes the commit and path. Two neighboring lines in the reader
can therefore end up in different runs. What would go wrong if the journal
stored only the visible range?

## Replay it in reverse

[Undo](tools/source-reviewer/decisions.py#L101-L116) checks that the action
is still the latest one and belongs to this workspace. It expands those runs
and flips the original decision. That last detail matters if the action was
**reopening** lines.

Return to [the assertions](tools/source-reviewer/test_server.py#L1188-L1197).
The first mark survives, the comment stays, and the two new marks disappear
from the activity total.

## Try to break the assumption

What if another tab reviewed one of the same lines first?
[The row count check](tools/source-reviewer/decisions.py#L64-L69) rejects a
partial update. Read [the conflict test](tools/source-reviewer/test_server.py#L1199-L1216)
to check that the other lines also roll back and that an old Undo request
cannot overwrite a newer decision.
