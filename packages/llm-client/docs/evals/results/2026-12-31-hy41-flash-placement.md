# Hy4.1-Flash on Basalt v0.12.0 · Prompt placement

[Probe methods](../responses/README.md#prompt-placement) · [Implementation evidence](../../RESEARCH.md#basalt-prompt-placement) · [Original survey](2026-12-31-hy41-flash-responses.md)

**The searched definition affected the prefix and also appeared in the
result.** Both routes reused the prefix primed with the exact function.
A different description or a missing function yielded zero reuse. Adding
the same words to a description cost 256 tokens in either single location
and 512 in native search. The explicit double placement and native search
shared all but the last input token.

**Late system and user turns shared the same cache behavior.** Interchanging
those roles reused all but the last input token. Editing the label broke
reuse. This tests rendering equivalence, without measuring authority.

`default` used Bifrost v1.6.6. `direct` reached Basalt without the gateway.
Both used `POST /v1/responses`. The search and role checks ran in two
batches with identical settings. Each batch passed its text baseline twice
on each route. The baseline below comes from the search batch.

Started 2026-12-31T13:31:44.344013+00:00 · Seed 430581 · 2 trials · Temperature 0.0 · Default output limit 2048 tokens

[Verdict rules](../README.md#reading-the-results) · Counts show successful trials.

- `default` requested `Hy4.1-Flash` · Reasoning in `reasoning.content`
- `direct` requested `Hy4.1-Flash` · Reasoning in `reasoning.content`

| Route | supported |
| --- | --- |
| `default` | 4 |
| `direct` | 4 |

All routes returned the same verdicts.

## Probe results

| Probe | default | direct |
| --- | --- | --- |
| [`text`](../text.md) | supported (2/2) | supported (2/2) |
| [`late_system_user_cache`](../responses/late_system_user_cache.md) | supported (2/2) | supported (2/2) |
| [`search_hoist_cache`](../responses/search_hoist_cache.md) | supported (2/2) | supported (2/2) |
| [`search_schema_copies`](../responses/search_schema_copies.md) | supported (2/2) | supported (2/2) |

## Late role comparison

Cached/input tokens for each prime → follow-up. The last two cases change only the late role, in opposite directions.

| Trial | Case | default | direct |
| --- | --- | --- | --- |
| 1 | stable | 0/1483 → 1482/1483 | 0/1482 → 1481/1482 |
| 1 | changed | 0/1481 → 0/1481 | 0/1482 → 0/1480 |
| 1 | user-system | 0/1479 → 1478/1479 | 0/1480 → 1479/1480 |
| 1 | system-user | 0/1481 → 1480/1481 | 0/1482 → 1481/1482 |
| 2 | stable | 0/1480 → 1479/1480 | 0/1483 → 1482/1483 |
| 2 | changed | 0/1481 → 0/1483 | 0/1479 → 0/1481 |
| 2 | user-system | 0/1480 → 1479/1480 | 0/1478 → 1477/1478 |
| 2 | system-user | 0/1482 → 1481/1482 | 0/1483 → 1482/1483 |

## Search prefix comparison

Cached/input tokens for each prime → follow-up. Stable and changed calibrate reuse. The search trials prime without the function, with an altered description, then with an exact match.

| Trial | Case | default | direct |
| --- | --- | --- | --- |
| 1 | stable | 0/1686 → 1688/1723 | 0/1686 → 1688/1723 |
| 1 | changed | 0/1685 → 0/1723 | 0/1689 → 0/1727 |
| 1 | absent | 0/1607 → 0/1842 | 0/1607 → 0/1842 |
| 1 | decoy | 0/1687 → 0/1843 | 0/1685 → 0/1841 |
| 1 | match | 0/1685 → 1687/1840 | 0/1688 → 1690/1843 |
| 2 | stable | 0/1688 → 1690/1725 | 0/1686 → 1688/1723 |
| 2 | changed | 0/1686 → 0/1724 | 0/1687 → 0/1725 |
| 2 | absent | 0/1608 → 0/1843 | 0/1605 → 0/1840 |
| 2 | decoy | 0/1687 → 0/1843 | 0/1685 → 0/1841 |
| 2 | match | 0/1685 → 1687/1840 | 0/1685 → 1687/1840 |

## Search description cost

Cached/input tokens for short → padded descriptions, with the change in input tokens in parentheses. Compare native search with the explicit one-copy and two-copy controls.

| Trial | Case | default | direct |
| --- | --- | --- | --- |
| 1 | upfront | 0/280 → 0/536 (+256) | 0/280 → 0/536 (+256) |
| 1 | result | 0/286 → 0/542 (+256) | 0/286 → 0/542 (+256) |
| 1 | both | 0/338 → 0/850 (+512) | 0/338 → 0/850 (+512) |
| 1 | search | 337/338 → 849/850 (+512) | 337/338 → 849/850 (+512) |
| 2 | upfront | 0/280 → 0/536 (+256) | 0/280 → 0/536 (+256) |
| 2 | result | 0/286 → 0/542 (+256) | 0/286 → 0/542 (+256) |
| 2 | both | 0/338 → 0/850 (+512) | 0/338 → 0/850 (+512) |
| 2 | search | 337/338 → 849/850 (+512) | 337/338 → 849/850 (+512) |

## Repeat this check

From `packages/llm-client`, with [both connections](../../CONNECTIONS.md)
configured, use a fresh seed to avoid warming the cache. To reproduce the
exact synthetic labels, add `--seed 430581`.

```sh
uv run examples/probe.py --transport responses --env default direct --temperature 0 --repeat 2 --only search_hoist_cache search_schema_copies late_system_user_cache --markdown placement.md --json placement.json
```

A follow-up can reuse a few tokens beyond the priming input, including
the generated acknowledgement. Each denominator is that request's own
input count. The placement probes request `reasoning.effort=none`.
The text baseline uses the route default.
