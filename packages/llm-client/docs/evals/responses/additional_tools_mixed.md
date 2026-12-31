# Call a late function alongside an upfront function

[`additional_tools_mixed`](README.md) · [Verdict rules](../README.md#reading-the-results)

Does an existing top-level declaration affect a function added later?

## Method

Use the [same parcel task](additional_tools.md) throughout. First verify that the
model selects the correct parcel function with both stock and parcel in `tools`.
Then verify that the parcel function works by itself inside `additional_tools`.
Repeat the second request with stock in the top-level list. No user or assistant
text contains the required function name, argument key or value.

## Decision

Both controls must pass. Require exactly one structured parcel call with the
correct key and enum value. A call to stock, a duplicate or a plain text answer
misses the target. The test checks whether the two inputs work together. It cannot
identify which component decides tool placement.
