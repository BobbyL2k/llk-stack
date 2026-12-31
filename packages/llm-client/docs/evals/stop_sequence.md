# Stop before a specified delimiter

[`stop_sequence`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can a caller terminate generation at a delimiter absent from the desired answer?

## Method

Ask for two random codes separated by a literal ` END `. Verify an exact full copy
first. Repeat the same prompt with that delimiter in the request's `stop` array.

## Decision

Pass only when the second answer equals the first code alone. Returning the full line,
including the delimiter or producing an empty answer fails. Failure to copy the
control is inconclusive.

The request tests one complete delimiter. It says nothing about overlapping stops or
streaming chunk boundaries.
