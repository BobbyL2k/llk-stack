# Call a function supplied via tool_search_output

[`search_call`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the model actually invoke a function introduced by search output?

## Method

Start from a synthetic search exchange. Verify a parcel call with the target declared
upfront. Remove that declaration and place its schema solely in
`tool_search_output.tools` on the matching reply. The final user request names only
the task.

## Decision

Require one structured parcel call matching the name, argument key and allowed value
from the search result. Repeating search, returning the name as prose or making up
arguments fails. The upfront control must pass first.

The harness does not execute the discovered tool. The check concerns whether the route
can express the requested call.
