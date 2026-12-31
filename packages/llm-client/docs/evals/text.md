# Generate an exact visible answer

[`text`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the route generate an exact visible answer through this client?

## Method

A user message asks for a fresh ten-character code and nothing else. The test uses the
same connection, client, token budget and sampling settings as the rest of the run.

## Decision

Pass only when the visible answer is exactly that code after trimming outer whitespace
and there are no calls. A mismatch means exact copying was not observed.

This is the prerequisite for the other probes. A failed baseline skips only the
corresponding repeat on this route. Check the connection or output budget before
interpreting the remaining rows.
