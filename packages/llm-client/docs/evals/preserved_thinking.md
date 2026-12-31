# Toggle text-turn recall with preserved_thinking

[`preserved_thinking`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Does the exact spelling `chat_template_kwargs.preserved_thinking` control recall
across text turns?

## Method

Verify the assistant can return `UNKNOWN` for an absent warehouse code and copy a
visible code. Insert a fresh code only in the prior assistant's `reasoning_content`.
Send that same history with `preserved_thinking=true` and then false.

## Decision

Require the exact code when enabled and exactly `UNKNOWN` when disabled. Consistent
recall in both settings and consistent absence in both settings fail. A failed control
is inconclusive.

The other spelling is a separate probe. This test cannot establish behavior during a
tool loop.
