# Hy4.1-Flash on Basalt v0.12.0 · Responses prompt placement

[Probe catalog](../responses/README.md#prompt-placement) · [Capability matrix](../../CAPABILITIES.md#local-basalt-deployments) · [Research appendix](../../RESEARCH.md#kv-cache-revalidation)

**A searched function affected the initial tool list on both routes.**
Only the exact upfront definition matched the search prefix. A missing
definition and a same-name decoy both missed. Padding added 256 input
tokens in each single location and 512 in native search. This agrees
with the [Basalt adapter](../../RESEARCH.md#basalt-prompt-placement)
placing the function upfront and retaining the result.

**Swapping late system and user roles preserved the measured prefix.**
All eight swaps read all but one input token. An early text edit missed.
This compares rendering and cannot establish instruction authority.
See [actual search calls](2026-12-31-hy41-flash-responses.md#reported-tokens)
and [direct Messages](2026-12-31-hy41-flash-messages.md#placement-evidence)
for the contrasting loading behavior.

`direct` reached Basalt v0.12.0. `default` used Bifrost v1.6.6.
The client used `/v1/responses` on both routes. The placement probes
request `reasoning.effort=none`. The baseline uses the route default.
Each pair has its own label. The token counts are reported by the
endpoint. A hit can include the generated acknowledgement. This run
supersedes earlier cache measurements.

Started 14:22:39 UTC, seed `183619670732803` · 2 trials per route · Temperature 0 · Default output limit 2,048 tokens

[Verdict rules](../README.md#reading-the-results) · Counts show successful trials.

- `direct` requested `Hy4.1-Flash` · Reasoning in `reasoning.content`
- `default` requested `Hy4.1-Flash` · Reasoning in `reasoning.content`

| Route | supported |
| --- | --- |
| `direct` | 4 |
| `default` | 4 |

All routes returned the same verdicts.

## Probe results

| Probe | direct | default |
| --- | --- | --- |
| [`text`](../text.md) | supported (2/2) | supported (2/2) |
| [`late_system_user_cache`](../responses/late_system_user_cache.md) | supported (2/2) | supported (2/2) |
| [`search_hoist_cache`](../responses/search_hoist_cache.md) | supported (2/2) | supported (2/2) |
| [`search_schema_copies`](../responses/search_schema_copies.md) | supported (2/2) | supported (2/2) |

## Late role comparison

Cached/input tokens for each prime → follow-up. The last two cases change only the late role, in opposite directions.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | stable | 0/1482 → 1481/1482 | 0/1482 → 1481/1482 |
| 1 | changed | 0/1481 → 0/1481 | 0/1483 → 0/1482 |
| 1 | user-system | 0/1479 → 1478/1479 | 0/1482 → 1481/1482 |
| 1 | system-user | 0/1482 → 1481/1482 | 0/1481 → 1480/1481 |
| 2 | stable | 0/1482 → 1481/1482 | 0/1480 → 1479/1480 |
| 2 | changed | 0/1480 → 0/1481 | 0/1484 → 0/1482 |
| 2 | user-system | 0/1482 → 1481/1482 | 0/1477 → 1476/1477 |
| 2 | system-user | 0/1480 → 1479/1480 | 0/1483 → 1482/1483 |

## Search prefix comparison

Cached/input tokens for each prime → follow-up. Stable and changed calibrate reuse. The search trials prime without the function, with an altered description, then with an exact match.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | stable | 0/1690 → 1692/1727 | 0/1691 → 1693/1728 |
| 1 | changed | 0/1691 → 0/1729 | 0/1689 → 0/1727 |
| 1 | absent | 0/1607 → 0/1850 | 0/1607 → 0/1850 |
| 1 | decoy | 0/1690 → 0/1850 | 0/1688 → 0/1848 |
| 1 | match | 0/1690 → 1692/1849 | 0/1689 → 1691/1848 |
| 2 | stable | 0/1689 → 1691/1726 | 0/1689 → 1691/1726 |
| 2 | changed | 0/1689 → 0/1727 | 0/1687 → 0/1725 |
| 2 | absent | 0/1611 → 0/1850 | 0/1606 → 0/1845 |
| 2 | decoy | 0/1689 → 0/1847 | 0/1689 → 0/1847 |
| 2 | match | 0/1688 → 1690/1845 | 0/1688 → 1690/1845 |

## Search description cost

Cached/input tokens for short → padded descriptions, with the change in input tokens in parentheses. Compare native search with the explicit one-copy and two-copy controls.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | upfront | 0/282 → 0/538 (+256) | 0/280 → 0/536 (+256) |
| 1 | result | 0/288 → 0/544 (+256) | 0/286 → 0/542 (+256) |
| 1 | both | 0/342 → 0/854 (+512) | 0/338 → 0/850 (+512) |
| 1 | search | 341/342 → 853/854 (+512) | 337/338 → 849/850 (+512) |
| 2 | upfront | 0/279 → 0/535 (+256) | 0/279 → 0/535 (+256) |
| 2 | result | 0/285 → 0/541 (+256) | 0/285 → 0/541 (+256) |
| 2 | both | 0/336 → 0/848 (+512) | 0/336 → 0/848 (+512) |
| 2 | search | 335/336 → 847/848 (+512) | 335/336 → 847/848 (+512) |

## Repeat this check

Use [both connections](../../CONNECTIONS.md) and a new seed. Run one model
at a time. The following command generates synthetic data and uses no
application handlers.

```sh
uv run examples/probe.py --transport responses --model Hy4.1-Flash --env direct default --only late_system_user_cache search_hoist_cache search_schema_copies --temperature 0 --max-tokens 2048 --timeout 600 --repeat 2 --markdown report.md --json report.json
```
