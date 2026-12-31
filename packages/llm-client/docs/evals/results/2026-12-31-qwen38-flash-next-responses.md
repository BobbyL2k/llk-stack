# Qwen3.8-Flash-Next on Basalt v0.12.0 · Responses follow-up

[Probe catalog](../responses/README.md#prompt-placement) · [Capability matrix](../../CAPABILITIES.md#local-basalt-deployments) · [Research appendix](../../RESEARCH.md#kv-cache-revalidation)

**Both routes lost reuse on the search loading turn.** All four calls
used the correct discovered function. Increasing the description length
by 256 tokens added 512 input tokens in native search. A late system
and user turn shared a prefix in both directions. All eight swaps read
all but seven input tokens.

**The placement test is inconclusive.** The exact eager prime was the
only hit in each completed comparison, but the model did not consistently
return `READY` on the priming turn. A second batch at 14:31:08 UTC,
seed `24871061644692`, completed one comparison on each route. The
second trial on each route stopped at the absent-function control.
Across both batches, two of four direct and one of four gateway trials
completed. The report below retains the first batch. See the
[Messages survey](2026-12-31-qwen38-flash-next-messages.md) for a
different placement result on the same model.

`direct` reached Basalt v0.12.0. `default` used Bifrost v1.6.6.
The client used `/v1/responses` on both routes. The placement probes
request `reasoning.effort=none`. The baseline uses the route default.
Each pair has its own label. The token counts are reported by the
endpoint. A hit can include the generated acknowledgement. This run supersedes any earlier cache measurements.

Started 14:30:00 UTC, seed `127470187947954` · 2 trials per route · Temperature 0 · Default output limit 2,048 tokens

[Verdict rules](../README.md#reading-the-results) · Counts show successful trials.

- `direct` requested `Qwen3.8-Flash-Next` · Reasoning in `reasoning.content`
- `default` requested `Qwen3.8-Flash-Next` · Reasoning in `reasoning.content`

| Route | supported | not_observed | inconclusive |
| --- | --- | --- | --- |
| `direct` | 4 | 1 | 1 |
| `default` | 4 | 1 | 1 |

All routes returned the same verdicts.

## Probe results

| Probe | direct | default |
| --- | --- | --- |
| [`text`](../text.md) | supported (2/2) | supported (2/2) |
| [`late_system`](../late_system.md) | supported (2/2) | supported (2/2) |
| [`search_cache`](../responses/search_cache.md) | not_observed (0/2) | not_observed (0/2) |
| [`late_system_user_cache`](../responses/late_system_user_cache.md) | supported (2/2) | supported (2/2) |
| [`search_hoist_cache`](../responses/search_hoist_cache.md) | inconclusive (1/2) | inconclusive (0/2) |
| [`search_schema_copies`](../responses/search_schema_copies.md) | supported (2/2) | supported (2/2) |

## Reported tokens

Output rows show completion tokens for requests capped at 1 (`output_limit`) or 24 (`output_budget`).
Cache rows show cached/prompt tokens for the initial long prompt and its follow-up. A dash means a measurement is unavailable.

| Probe | Trial | direct | default |
| --- | --- | --- | --- |
| `search_cache` | 1 | 0/1808 → 0/2122 | 0/1807 → 0/2059 |
| `search_cache` | 2 | 0/1809 → 0/2135 | 0/1808 → 0/2072 |

## Late role comparison

Cached/input tokens for each prime → follow-up. The last two cases change only the late role, in opposite directions.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | stable | 0/1475 → 1468/1475 | 0/1482 → 1475/1482 |
| 1 | changed | 0/1478 → 0/1478 | 0/1480 → 0/1480 |
| 1 | user-system | 0/1479 → 1472/1479 | 0/1478 → 1471/1478 |
| 1 | system-user | 0/1478 → 1471/1478 | 0/1482 → 1475/1482 |
| 2 | stable | 0/1481 → 1474/1481 | 0/1477 → 1470/1477 |
| 2 | changed | 0/1480 → 0/1479 | 0/1478 → 0/1478 |
| 2 | user-system | 0/1477 → 1470/1477 | 0/1478 → 1471/1478 |
| 2 | system-user | 0/1478 → 1471/1478 | 0/1478 → 1471/1478 |

## Search prefix comparison

Cached/input tokens for each prime → follow-up. Stable and changed calibrate reuse. The search trials prime without the function, with an altered description, then with an exact match.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | stable | 0/1800 → 1801/1839 | 0/1798 → 1799/1837 |
| 1 | changed | 0/1800 → 0/1840 | 0/1798 → 0/1838 |
| 1 | absent | 0/1698 → — | 0/1699 → — |
| 1 | decoy | — → — | — → — |
| 1 | match | — → — | — → — |
| 2 | stable | 0/1799 → 1800/1838 | 0/1801 → — |
| 2 | changed | 0/1799 → 0/1839 | — → — |
| 2 | absent | 0/1698 → 0/1983 | — → — |
| 2 | decoy | 0/1800 → 0/1984 | — → — |
| 2 | match | 0/1801 → 1802/1984 | — → — |

## Search description cost

Cached/input tokens for short → padded descriptions, with the change in input tokens in parentheses. Compare native search with the explicit one-copy and two-copy controls.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | upfront | 0/395 → 0/651 (+256) | 0/396 → 0/652 (+256) |
| 1 | result | 0/391 → 0/647 (+256) | 0/392 → 0/648 (+256) |
| 1 | both | 0/459 → 0/971 (+512) | 0/461 → 0/973 (+512) |
| 1 | search | 452/459 → 964/971 (+512) | 454/461 → 966/973 (+512) |
| 2 | upfront | 0/395 → 0/651 (+256) | 0/397 → 0/653 (+256) |
| 2 | result | 0/391 → 0/647 (+256) | 0/393 → 0/649 (+256) |
| 2 | both | 0/459 → 0/971 (+512) | 0/463 → 0/975 (+512) |
| 2 | search | 452/459 → 964/971 (+512) | 456/463 → 968/975 (+512) |

## Checks that did not pass

- `direct` · `search_cache` · `not_observed` · reuse the prefix when calling the discovered function · finish `tool_calls`, calls 1
- `default` · `search_cache` · `not_observed` · reuse the prefix when calling the discovered function · finish `tool_calls`, calls 1
- `direct` · `search_hoist_cache` · `inconclusive` · prime absent (control) · finish `stop`, calls 0
- `default` · `search_hoist_cache` · `inconclusive` · prime absent (control) · finish `stop`, calls 0, `inconclusive` · prime stable (control) · finish `stop`, calls 0

## Repeat this check

Use [both connections](../../CONNECTIONS.md) and a new seed. Run one model
at a time. The following command generates synthetic data and uses no
application handlers.

```sh
uv run examples/probe.py --transport responses --model Qwen3.8-Flash-Next --env direct default --only late_system search_cache late_system_user_cache search_hoist_cache search_schema_copies --temperature 0 --max-tokens 2048 --timeout 600 --repeat 2 --markdown report.md --json report.json
```
