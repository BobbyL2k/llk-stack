# Honor and report the matching stop sequence

[`stop_sequence`](README.md) · [Verdict rules](../README.md#reading-the-results)

Will the endpoint stop at a configured delimiter and identify it?

## Method

Ask for a line containing two opaque labels separated by ` END `. First
verify that the entire line appears. Repeat with the delimiter as the
only item in `stop_sequences`.

## Decision

Require only the first label, zero calls, a native `stop_reason` of
`stop_sequence` and the exact delimiter in `stop_sequence`. A failed
full-line control is inconclusive. Merely omitting the second label
cannot establish native stopping.
