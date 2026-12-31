# Hy4.1-Flash on Basalt v0.12.0 · Messages

[Probe catalog](../messages/README.md) · [Capability matrix](../../CAPABILITIES.md#local-basalt-deployments) · [Research appendix](../../RESEARCH.md#kv-cache-revalidation)

**Use direct Messages for deferred loading on Hy4.1-Flash.** The
model called the discovered lookup with a value available only in its
description. It read 1,720/1,819 and 1,717/1,818 input tokens from cache.
First sending the definition after search also worked, with 1,718/1,820
and 1,714/1,815 tokens read. Both full search and result exchanges passed.

**The Bifrost route exposed the description early.** A plain name
revealed its opaque token twice. This failed the predeclared hiding
requirement before any loading measurement. When the definition first
arrived after search, both calls were correct and both read zero cached
tokens. The [fixed dispatcher](../messages/dispatch_cache.md) preserved
reuse and delivered the exact nested arguments twice on each route.

**Both routes reused the newly loaded definition on the next turn.**
The [continuation check](../messages/reference_continuation_cache.md)
put 1,400 words inside the definition and returned a fresh shipment code.
Each final answer matched and each request read all but 19 input tokens
from cache. This measurement is independent of the loading-turn test.

## Placement evidence

An absent-definition prime was the only matching search case on direct
Basalt. Through Bifrost, only the exact eager definition matched. The
same-name decoy missed on both routes. Stable and changed controls
passed in both trials. These are [prefix comparisons](#search-prefix-comparison).
They cannot identify which component changed the request.

In the standalone [visibility check](../messages/reference_visibility.md),
one direct plain-name answer missed the required `NONE` without returning
the secret. That check stays inconclusive. Selective loading, a real
search and [description growth](#deferred-description-cost) test separate
aspects of the behavior.

## Survey coverage

`direct` reached Basalt v0.12.0. `default` used Bifrost v1.6.6.
The client used `/v1/messages` directly and `/anthropic/v1/messages`
through Bifrost. Counters are reported cache reads over total input,
including cache creation. No explicit cache breakpoint was supplied.

The `reference_cost` and `reference_continuation_cache` rows use
a second run at 14:19:51 UTC, seed `209037257948019` with distinct lookup names
per route. Both new baselines passed twice. In that run the standalone
visibility check again passed once directly and never through Bifrost.
Both eager expansion forks missed on each route. The deferred forks
passed directly and missed through Bifrost. These extra attempts are
separate from the counts below. Pre-14:10 UTC cache readings are invalid.

Started 14:10:50 UTC, seed `247784919058408` · 2 trials per route · Temperature 0 · Default output limit 2,048 tokens

[Verdict rules](../README.md#reading-the-results) · Counts show successful trials.

- `direct` requested `Hy4.1-Flash` · Reasoning in `thinking`
- `default` requested `Hy4.1-Flash` · Reasoning in `thinking`

| Route | supported | not_observed | rejected | inconclusive |
| --- | --- | --- | --- | --- |
| `direct` | 37 | 3 | 0 | 5 |
| `default` | 25 | 16 | 1 | 3 |

**Different verdicts** · [`reference_selection`](../messages/reference_selection.md), [`reference_result`](../messages/reference_result.md), [`reference_cache`](../messages/reference_cache.md), [`reference_late_cache`](../messages/reference_late_cache.md), [`reference_prefix_cache`](../messages/reference_prefix_cache.md), [`reference_cost`](../messages/reference_cost.md), [`output_limit`](../output_limit.md), [`output_budget`](../output_budget.md), [`stop_sequence`](../messages/stop_sequence.md), [`expanded_tool_cache`](../expanded_tool_cache.md), [`deferred_tool_cache`](../deferred_tool_cache.md), [`replay_declared_thinking`](../messages/replay_declared_thinking.md), [`tool_schema`](../tool_schema.md), [`tool_choice_none`](../messages/tool_choice_none.md), [`deferred_tool`](../deferred_tool.md), [`tool_choice_required`](../messages/tool_choice_required.md), [`parallel_tool_calls`](../messages/parallel_tool_calls.md)

## Probe results

| Probe | direct | default |
| --- | --- | --- |
| [`text`](../text.md) | supported (2/2) | supported (2/2) |
| [`reference_visibility`](../messages/reference_visibility.md) | inconclusive (1/2) | inconclusive (0/2) |
| [`reference_selection`](../messages/reference_selection.md) | supported (2/2) | not_observed (0/2) |
| [`reference_result`](../messages/reference_result.md) | supported (2/2) | not_observed (0/2) |
| [`reference_cache`](../messages/reference_cache.md) | supported (2/2) | not_observed (0/2) |
| [`reference_late_cache`](../messages/reference_late_cache.md) | supported (2/2) | not_observed (0/2) |
| [`reference_continuation_cache`](../messages/reference_continuation_cache.md) | supported (2/2) | supported (2/2) |
| [`reference_prefix_cache`](../messages/reference_prefix_cache.md) | supported (2/2) | not_observed (0/2) |
| [`reference_cost`](../messages/reference_cost.md) | supported (2/2) | not_observed (0/2) |
| [`dispatch_cache`](../messages/dispatch_cache.md) | supported (2/2) | supported (2/2) |
| [`history_user`](../history_user.md) | supported (2/2) | supported (2/2) |
| [`history_assistant`](../history_assistant.md) | supported (2/2) | supported (2/2) |
| [`initial_system`](../messages/initial_system.md) | supported (2/2) | supported (2/2) |
| [`response_schema`](../messages/response_schema.md) | supported (2/2) | supported (2/2) |
| [`output_limit`](../output_limit.md) | supported (2/2) | not_observed (0/2) |
| [`output_budget`](../output_budget.md) | supported (2/2) | not_observed (0/2) |
| [`late_system`](../messages/late_system.md) | supported (2/2) | supported (2/2) |
| [`stop_sequence`](../messages/stop_sequence.md) | supported (2/2) | not_observed (0/2) |
| [`prefix_cache`](../prefix_cache.md) | not_observed (0/2) | not_observed (0/2) |
| [`identical_cache`](../identical_cache.md) | supported (2/2) | supported (2/2) |
| [`continuation_cache`](../continuation_cache.md) | supported (2/2) | supported (2/2) |
| [`stable_tool_cache`](../stable_tool_cache.md) | supported (2/2) | supported (2/2) |
| [`expanded_tool_cache`](../expanded_tool_cache.md) | inconclusive (0/2) | not_observed (0/2) |
| [`deferred_tool_cache`](../deferred_tool_cache.md) | supported (2/2) | inconclusive (0/2) |
| [`reasoning_default`](../messages/reasoning_default.md) | supported (2/2) | supported (2/2) |
| [`thinking_control`](../messages/thinking_control.md) | supported (2/2) | supported (2/2) |
| [`replay_text_thinking`](../messages/replay_text_thinking.md) | not_observed (0/2) | not_observed (0/2) |
| [`replay_declared_thinking`](../messages/replay_declared_thinking.md) | supported (2/2) | not_observed (0/2) |
| [`replay_tool_thinking`](../messages/replay_tool_thinking.md) | inconclusive (0/2) | inconclusive (0/2) |
| [`tool_names`](../tool_names.md) | supported (2/2) | supported (2/2) |
| [`tool_order`](../tool_order.md) | not_observed (0/2) | not_observed (0/2) |
| [`tool_description`](../tool_description.md) | supported (2/2) | supported (2/2) |
| [`tool_call`](../tool_call.md) | supported (2/2) | supported (2/2) |
| [`tool_schema_visibility`](../tool_schema_visibility.md) | supported (2/2) | supported (2/2) |
| [`tool_schema`](../tool_schema.md) | inconclusive (1/2) | supported (2/2) |
| [`tool_schema_no_think`](../messages/tool_schema_no_think.md) | supported (2/2) | supported (2/2) |
| [`tool_result`](../tool_result.md) | supported (2/2) | supported (2/2) |
| [`assistant_call`](../assistant_call.md) | supported (2/2) | supported (2/2) |
| [`parallel_calls`](../parallel_calls.md) | supported (2/2) | supported (2/2) |
| [`reversed_results`](../reversed_results.md) | supported (2/2) | supported (2/2) |
| [`tool_choice_named`](../messages/tool_choice_named.md) | supported (2/2) | supported (2/2) |
| [`tool_choice_none`](../messages/tool_choice_none.md) | inconclusive (1/2) | supported (2/2) |
| [`deferred_tool`](../deferred_tool.md) | supported (2/2) | not_observed (0/2) |
| [`tool_choice_required`](../messages/tool_choice_required.md) | supported (2/2) | rejected (0/2) |
| [`parallel_tool_calls`](../messages/parallel_tool_calls.md) | supported (2/2) | not_observed (0/2) |

## Reported tokens

Output rows show completion tokens for requests capped at 1 (`output_limit`) or 24 (`output_budget`).
Cache rows show cached/prompt tokens for the initial long prompt and its follow-up. A dash means a measurement is unavailable.

| Probe | Trial | direct | default |
| --- | --- | --- | --- |
| `reference_cache` | 1 | 0/1641 → 1720/1819 | — |
| `reference_cache` | 2 | 0/1638 → 1717/1818 | — |
| `reference_late_cache` | 1 | 0/1639 → 1718/1820 | 0/1638 → 0/1747 |
| `reference_late_cache` | 2 | 0/1640 → 1714/1815 | 0/1641 → 0/1748 |
| `reference_continuation_cache` | 1 | 222/1723 → 1752/1771 | 0/1719 → 1746/1765 |
| `reference_continuation_cache` | 2 | 222/1723 → 1751/1770 | 0/1722 → 1751/1770 |
| `dispatch_cache` | 1 | 0/1705 → 1768/1872 | 0/1705 → 1704/1817 |
| `dispatch_cache` | 2 | 0/1706 → 1769/1873 | 0/1706 → 1705/1818 |
| `output_limit` | 1 | 1 | 16 |
| `output_limit` | 2 | 1 | 16 |
| `output_budget` | 1 | 24 | 24 |
| `output_budget` | 2 | 24 | 24 |
| `prefix_cache` | 1 | 0/1456 → 0/1456 | 0/1456 → 0/1456 |
| `prefix_cache` | 2 | 0/1455 → 0/1455 | 0/1456 → 0/1456 |
| `identical_cache` | 1 | 0/1455 → 1454/1455 | 0/1455 → 1454/1455 |
| `identical_cache` | 2 | 0/1456 → 1455/1456 | 0/1456 → 1455/1456 |
| `continuation_cache` | 1 | 0/1454 → 1453/1478 | 0/1456 → 1455/1480 |
| `continuation_cache` | 2 | 0/1452 → 1451/1476 | 0/1453 → 1452/1477 |
| `stable_tool_cache` | 1 | 0/1605 → 1695/1731 | 0/1605 → 1604/1645 |
| `stable_tool_cache` | 2 | 0/1606 → 1645/1682 | 0/1607 → 1606/1647 |
| `expanded_tool_cache` | 1 | — | 0/1605 → 0/1682 |
| `expanded_tool_cache` | 2 | — | 0/1610 → 0/1689 |
| `deferred_tool_cache` | 1 | 0/1606 → 1813/1850 | 0/1609 → 0/1689 |
| `deferred_tool_cache` | 2 | 0/1605 → 1769/1804 | — |

## Search prefix comparison

Cached/input tokens for each prime → follow-up. Stable and changed calibrate reuse. The search trials prime without the function, with an altered description, then with an exact match.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | stable | 0/1694 → 1696/1777 | 0/1694 → 1696/1777 |
| 1 | changed | 0/1673 → 0/1776 | 0/1675 → 0/1778 |
| 1 | absent | 0/1608 → 1610/1772 | 0/1605 → 0/1767 |
| 1 | decoy | 0/1674 → 0/1770 | 0/1676 → 0/1770 |
| 1 | match | 0/1694 → 0/1770 | 0/1695 → 1697/1769 |
| 2 | stable | 0/1690 → 1692/1772 | 0/1692 → 1694/1774 |
| 2 | changed | 0/1672 → 0/1774 | 0/1671 → 0/1773 |
| 2 | absent | 0/1606 → 1608/1767 | 0/1609 → 0/1768 |
| 2 | decoy | 0/1669 → 0/1765 | 0/1672 → 0/1766 |
| 2 | match | 0/1693 → 0/1769 | 0/1693 → 1695/1767 |

## Deferred description cost

Cached/input tokens for short → padded descriptions, with the change in input tokens in parentheses. Compare an eager definition, a deferred definition with a plain name and a tool reference.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | eager | 0/337 → 0/593 (+256) | 0/329 → 0/585 (+256) |
| 1 | hidden | 0/246 → 245/246 (+0) | 328/329 → 584/585 (+256) |
| 1 | loaded | 0/329 → 0/585 (+256) | 0/323 → 0/579 (+256) |
| 2 | eager | 0/325 → 0/581 (+256) | 0/327 → 0/583 (+256) |
| 2 | hidden | 0/242 → 241/242 (+0) | 326/327 → 582/583 (+256) |
| 2 | loaded | 0/321 → 0/577 (+256) | 0/320 → 0/576 (+256) |

## Checks that did not pass

- `direct` · `reference_visibility` · `inconclusive` · name alone does not reveal the token (control) · finish `stop`, calls 0
- `default` · `reference_visibility` · `inconclusive` · name alone does not reveal the token (all markers in text, no structured call) (control) · finish `stop`, calls 0
- `default` · `reference_selection` · `not_observed` · first alone · finish `stop`, calls 0
- `default` · `reference_result` · `not_observed` · only search visible before discovery · finish `stop`, calls 0
- `default` · `reference_cache` · `not_observed` · only search visible before discovery · finish `stop`, calls 0
- `default` · `reference_late_cache` · `not_observed` · call referenced tool and reuse the search prefix · finish `tool_calls`, calls 1
- `default` · `reference_prefix_cache` · `not_observed` · reuse match · finish `tool_calls`, calls 1
- `default` · `reference_cost` · `not_observed` · loaded padded · finish `stop`, calls 0
- `default` · `output_limit` · `not_observed` · truncate at 1 · finish `stop`, calls 0
- `default` · `output_budget` · `not_observed` · truncate at 24 · finish `stop`, calls 0
- `default` · `stop_sequence` · `not_observed` · stop at delimiter · finish `stop`, calls 0
- `direct` · `prefix_cache` · `not_observed` · reuse at least half the original prompt · finish `stop`, calls 0
- `default` · `prefix_cache` · `not_observed` · reuse at least half the original prompt · finish `stop`, calls 0
- `direct` · `expanded_tool_cache` · `inconclusive` · initial turn (control) · finish `tool_calls`, calls 1
- `default` · `expanded_tool_cache` · `not_observed` · expected tool visibility and prefix reuse · finish `stop`, calls 0
- `default` · `deferred_tool_cache` · `not_observed` · expected tool visibility and prefix reuse · finish `stop`, calls 0, `inconclusive` · initial turn (control) · finish `tool_calls`, calls 1
- `direct` · `replay_text_thinking` · `not_observed` · read code only in thinking · finish `stop`, calls 0
- `default` · `replay_text_thinking` · `not_observed` · read code only in thinking · finish `stop`, calls 0
- `default` · `replay_declared_thinking` · `not_observed` · read code only in thinking · finish `stop`, calls 0
- `direct` · `replay_tool_thinking` · `not_observed` · read code only in thinking · finish `stop`, calls 0, `inconclusive` · ordinary text code (control) · finish `stop`, calls 0
- `default` · `replay_tool_thinking` · `not_observed` · read code only in thinking · finish `stop`, calls 0, `inconclusive` · ordinary text code (control) · finish `stop`, calls 0
- `direct` · `tool_order` · `not_observed` · report a first · finish `stop`, calls 0
- `default` · `tool_order` · `not_observed` · report a first · finish `stop`, calls 0
- `direct` · `tool_schema` · `not_observed` · call with schema-only arguments (all markers in text, no structured call) · finish `stop`, calls 0
- `direct` · `tool_choice_none` · `not_observed` · disable calls · finish `stop`, calls 0
- `default` · `deferred_tool` · `not_observed` · hide only the deferred name · finish `stop`, calls 0
- `default` · `tool_choice_required` · `rejected` · force a function call (HTTP 400)
- `default` · `parallel_tool_calls` · `not_observed` · allow only one call · finish `tool_calls`, calls 2

## Repeat this check

Use [both connections](../../CONNECTIONS.md) and a new seed. Run one model
at a time. The following command generates synthetic data and uses no
application handlers.

```sh
uv run examples/probe.py --transport messages --model Hy4.1-Flash --env direct default --bifrost default --temperature 0 --max-tokens 2048 --timeout 600 --repeat 2 --markdown report.md --json report.json
```
