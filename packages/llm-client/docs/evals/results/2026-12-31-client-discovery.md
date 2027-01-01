# Client-side tool loading on Basalt v0.12.0

Measured 2026-12-31 UTC, directly and through Bifrost v1.6.6.
[Implementation](../../TOOLS.md#client-side-tool-loading) · [Evidence](../../RESEARCH.md#client-side-tool-loading-on-basalt)

**The model could read a function description while reusing the prefix in
21 of 24 trials. No route produced a verified call to the new function.**
Only search appeared in the request-wide tools. The new schema arrived as
ordinary JSON text in the search result. No handlers ran.

Each cell shows two trials in order. Y means supported, N means a completed
answer missed the target, ? means inconclusive and E means the client could
not process the reply. All eager invocation controls passed.

| Model | API | Route | [Read](../client_visibility.md) | [Call](../client_call.md) | [Types](../client_types.md) | [Read + cache](../client_visibility_cache.md) | [Call + cache](../client_cache.md) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen3.8-Flash-Next | Chat | Direct | YY | EN | EN | YY | ?E |
| Qwen3.8-Flash-Next | Chat | Bifrost | YY | NN | NN | YY | EE |
| Qwen3.8-Flash-Next | Responses | Direct | YY | NE | EN | YY | EE |
| Qwen3.8-Flash-Next | Responses | Bifrost | YY | NE | NN | Y? | ?? |
| Hy4.1-Flash | Chat | Direct | ?Y | NN | NN | YY | ?? |
| Hy4.1-Flash | Chat | Bifrost | YY | NN | NN | YY | ?? |
| Hy4.1-Flash | Responses | Direct | ?Y | NN | NN | YY | ?? |
| Hy4.1-Flash | Responses | Bifrost | ?Y | NN | NN | YY | ?? |
| Muse-Glimmer-1.5 | Chat | Direct | ?Y | NN | NN | YY | ?? |
| Muse-Glimmer-1.5 | Chat | Bifrost | ?Y | NN | NN | YY | ?? |
| Muse-Glimmer-1.5 | Responses | Direct | YY | NN | NN | ?Y | ?? |
| Muse-Glimmer-1.5 | Responses | Bifrost | YY | NN | NN | ?Y | ?? |

- The synthetic read test passed 19 times. Five controls failed, twice on
  the eager token and three times on the name-only response.
- The basic call check had 21 mismatches and three unusable replies.
  The typed check had 22 mismatches and two unusable replies. A repeated
  search does not tell us how the endpoint would parse lookup arguments.
- The cache test with a real lookup had 19 inconclusive trials and five
  unusable replies. No successful invocation qualified for cache scoring.

## Reading after a real search

Each pair shows cached/input tokens on search → follow-up. The successful
trials required the exact hidden token. One Qwen search failed the control
(—). Two Muse follow-ups missed the text check despite high counters.
Generated search tokens can also contribute to the second cached count.

| Model | API | Route | Trial 1 | Trial 2 |
| --- | --- | --- | --- | --- |
| Qwen3.8-Flash-Next | Chat | Direct | 0/1768 → 1871/1988 | 0/1769 → 1872/1993 |
| Qwen3.8-Flash-Next | Chat | Bifrost | 0/1769 → 1814/1931 | 0/1771 → 1860/1981 |
| Qwen3.8-Flash-Next | Responses | Direct | 0/1770 → 1871/1989 | 0/1769 → 1814/1935 |
| Qwen3.8-Flash-Next | Responses | Bifrost | 0/1768 → 1763/1901 | — |
| Hy4.1-Flash | Chat | Direct | 0/1641 → 1688/1789 | 0/1641 → 1688/1787 |
| Hy4.1-Flash | Chat | Bifrost | 0/1641 → 1681/1782 | 0/1642 → 1689/1788 |
| Hy4.1-Flash | Responses | Direct | 0/1643 → 1690/1791 | 0/1640 → 1687/1788 |
| Hy4.1-Flash | Responses | Bifrost | 0/1642 → 1641/1750 | 0/1641 → 1640/1749 |
| Muse-Glimmer-1.5 | Chat | Direct | 0/2109 → 2238/2346 | 0/2112 → 2312/2420 |
| Muse-Glimmer-1.5 | Chat | Bifrost | 0/2109 → 2306/2414 | 0/2111 → 2242/2350 |
| Muse-Glimmer-1.5 | Responses | Direct | 0/2111 → 2310/2420 | 0/2110 → 2308/2418 |
| Muse-Glimmer-1.5 | Responses | Bifrost | 0/2111 → 2109/2269 | 0/2109 → 2107/2267 |

## Reproduction

Basalt v0.12.0 has [no per-request opt-out for tool grammar](../../RESEARCH.md#can-a-request-disable-tool-grammar).
To compare against an unconstrained run, disable grammar on the tested
model entry first. The results above do not establish the live setting.

Run from the package directory, choosing the model and seed below. Use
`--transport responses` for Responses. On Hy include `client_visibility_cache`
in the main run. For Qwen and Muse run it separately with the second seed.
Use fresh seeds to obtain independent cache measurements.

```sh
uv run examples/probe.py --transport chat_completion --connection direct default \
  --model Qwen3.8-Flash-Next --seed 162041076966110 --temperature 0 \
  --max-tokens 2048 --timeout 600 --repeat 2 \
  --only client_visibility client_call client_types client_cache
```

| Model | API | Main seed | Read + cache seed |
| --- | --- | --- | --- |
| Qwen3.8-Flash-Next | Chat | 162041076966110 | 169416370524384 |
| Qwen3.8-Flash-Next | Responses | 70340414904544 | 142555890531146 |
| Hy4.1-Flash | Chat | 222894676790730 | included |
| Hy4.1-Flash | Responses | 50199680997784 | included |
| Muse-Glimmer-1.5 | Chat | 100270578988686 | 252175005782062 |
| Muse-Glimmer-1.5 | Responses | 63525991117482 | 8685686499357 |
