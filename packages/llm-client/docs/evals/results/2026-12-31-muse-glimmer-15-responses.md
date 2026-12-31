# Muse-Glimmer-1.5 on Basalt v0.12.0 · Responses follow-up

[Probe catalog](../responses/README.md#prompt-placement) · [Capability matrix](../../CAPABILITIES.md#local-basalt-deployments) · [Research appendix](../../RESEARCH.md#kv-cache-revalidation)

**Late roles showed distinct cache behavior.** The main direct tests
read the labels correctly and missed on all four swaps. Identical
controls hit. One gateway swap failed the label check. See the
[independent repeat](../../RESEARCH.md#muse-glimmer-15-on-basalt-v0120)
for the opposite pattern of failed controls. Five complete comparisons
across both batches missed in both directions. Instruction authority
was outside the test.

**All four native search loading calls were correct and had zero reads.**
Only the matching eager prime hit when placement controls completed.
The gateway completed both comparisons. Direct Basalt completed one.
Both routes missed the initial description-cost control. The number
of rendered copies remains unknown. Compare the [Messages survey](2026-12-31-muse-glimmer-15-messages.md).

## Collection

The table retains the 11-check main run. At 14:38:58 UTC, seed
`105919702027334` repeated four checks. The short system-label check
passed twice on each route after missing twice in the main run. Both
gateway role comparisons completed and both direct attempts stopped
on the system-to-user prime. Only the gateway completed the search
placement controls twice. Neither route passed description-cost calibration.

`direct` reached Basalt v0.12.0. `default` used Bifrost v1.6.6.
The client used `/v1/responses` on both routes. The placement probes
request `reasoning.effort=none`. The baseline uses the route default.
Each pair has its own label. The token counts are reported by the
endpoint. A hit can include the generated acknowledgement. These runs
supersede the withdrawn measurements.

Started 14:36:54 UTC, seed `192487646163035` · 2 trials per route · Temperature 0 · Default output limit 2,048 tokens

[Verdict rules](../README.md#reading-the-results) · Counts show successful trials.

- `direct` requested `Muse-Glimmer-1.5` · Reasoning in `reasoning.content`
- `default` requested `Muse-Glimmer-1.5` · Reasoning in `reasoning.content`

| Route | supported | not_observed | inconclusive |
| --- | --- | --- | --- |
| `direct` | 5 | 4 | 2 |
| `default` | 6 | 3 | 2 |

**Different verdicts** · [`late_system_user_cache`](../responses/late_system_user_cache.md), [`search_hoist_cache`](../responses/search_hoist_cache.md)

## Probe results

| Probe | direct | default |
| --- | --- | --- |
| [`text`](../text.md) | supported (2/2) | supported (2/2) |
| [`late_system`](../late_system.md) | not_observed (0/2) | not_observed (0/2) |
| [`response_schema`](../responses/response_schema.md) | supported (2/2) | supported (2/2) |
| [`search_cache`](../responses/search_cache.md) | not_observed (0/2) | not_observed (0/2) |
| [`late_system_user_cache`](../responses/late_system_user_cache.md) | not_observed (0/2) | inconclusive (0/2) |
| [`search_hoist_cache`](../responses/search_hoist_cache.md) | inconclusive (1/2) | supported (2/2) |
| [`search_schema_copies`](../responses/search_schema_copies.md) | inconclusive (0/2) | inconclusive (0/2) |
| [`reasoning_effort`](../responses/reasoning_effort.md) | not_observed (0/2) | not_observed (0/2) |
| [`assistant_call`](../assistant_call.md) | supported (2/2) | supported (2/2) |
| [`parallel_calls`](../parallel_calls.md) | supported (2/2) | supported (2/2) |
| [`reversed_results`](../reversed_results.md) | supported (2/2) | supported (2/2) |

## Reported tokens

Output rows show completion tokens for requests capped at 1 (`output_limit`) or 24 (`output_budget`).
Cache rows show cached/prompt tokens for the initial long prompt and its follow-up. A dash means a measurement is unavailable.

| Probe | Trial | direct | default |
| --- | --- | --- | --- |
| `search_cache` | 1 | 0/2145 → 0/2563 | 0/2145 → 0/2394 |
| `search_cache` | 2 | 0/2146 → 0/2501 | 0/2145 → 0/2396 |

## Late role comparison

Cached/input tokens for each prime → follow-up. The last two cases change only the late role, in opposite directions.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | stable | 0/1609 → 1607/1609 | 0/1611 → 1609/1611 |
| 1 | changed | 0/1607 → 0/1606 | 0/1609 → 0/1607 |
| 1 | user-system | 0/1608 → 0/1608 | 0/1607 → 0/1607 |
| 1 | system-user | 0/1607 → 0/1607 | — → — |
| 2 | stable | 0/1606 → 1604/1606 | 0/1610 → 1608/1610 |
| 2 | changed | 0/1608 → 0/1607 | 0/1608 → 0/1608 |
| 2 | user-system | 0/1607 → 0/1607 | 0/1607 → 0/1607 |
| 2 | system-user | 0/1607 → 0/1607 | 0/1606 → 0/1606 |

## Search prefix comparison

Cached/input tokens for each prime → follow-up. Stable and changed calibrate reuse. The search trials prime without the function, with an altered description, then with an exact match.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | stable | 0/2157 → 2155/2192 | 0/2158 → 2156/2193 |
| 1 | changed | — → — | 0/2154 → 0/2190 |
| 1 | absent | — → — | 0/2074 → 0/2339 |
| 1 | decoy | — → — | 0/2157 → 0/2342 |
| 1 | match | — → — | 0/2158 → 2156/2342 |
| 2 | stable | 0/2155 → 2153/2190 | 0/2155 → 2153/2190 |
| 2 | changed | 0/2153 → 0/2189 | 0/2154 → 0/2190 |
| 2 | absent | 0/2074 → 0/2335 | 0/2077 → 0/2338 |
| 2 | decoy | 0/2155 → 0/2338 | 0/2153 → 0/2336 |
| 2 | match | 0/2155 → 2153/2337 | 0/2156 → 2154/2338 |

## Search description cost

Cached/input tokens for short → padded descriptions, with the change in input tokens in parentheses. Compare native search with the explicit one-copy and two-copy controls.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | upfront | 0/782 → — | 0/781 → — |
| 1 | result | — → — | — → — |
| 1 | both | — → — | — → — |
| 1 | search | — → — | — → — |
| 2 | upfront | 0/782 → — | 0/781 → — |
| 2 | result | — → — | — → — |
| 2 | both | — → — | — → — |
| 2 | search | — → — | — → — |

## Checks that did not pass

- `direct` · `late_system` · `not_observed` · read system label · finish `stop`, calls 0
- `default` · `late_system` · `not_observed` · read system label · finish `stop`, calls 0
- `direct` · `search_cache` · `not_observed` · reuse the prefix when calling the discovered function · finish `tool_calls`, calls 1
- `default` · `search_cache` · `not_observed` · reuse the prefix when calling the discovered function · finish `tool_calls`, calls 1
- `direct` · `late_system_user_cache` · `not_observed` · reuse system-user · finish `stop`, calls 0
- `default` · `late_system_user_cache` · `inconclusive` · reuse user-system (insufficient evidence) · finish `stop`, calls 0, `not_observed` · reuse system-user · finish `stop`, calls 0
- `direct` · `search_hoist_cache` · `inconclusive` · reuse stable (insufficient evidence) (control) · finish `tool_calls`, calls 1
- `direct` · `search_schema_copies` · `inconclusive` · upfront short (insufficient evidence) (control) · finish `stop`, calls 0
- `default` · `search_schema_copies` · `inconclusive` · upfront short (insufficient evidence) (control) · finish `stop`, calls 0
- `direct` · `reasoning_effort` · `not_observed` · suppress reasoning · finish `stop`, calls 0
- `default` · `reasoning_effort` · `not_observed` · suppress reasoning · finish `stop`, calls 0

## Repeat this check

Use [both connections](../../CONNECTIONS.md) and a new seed. Run one model
at a time. The following command generates synthetic data and uses no
application handlers.

```sh
uv run examples/probe.py --transport responses --model Muse-Glimmer-1.5 --env direct default --only late_system response_schema search_cache late_system_user_cache search_hoist_cache search_schema_copies reasoning_effort assistant_call parallel_calls reversed_results --temperature 0 --max-tokens 2048 --timeout 600 --repeat 2 --markdown report.md --json report.json
```
