# Qwen3.8-Flash-Next on Basalt v0.12.0 · Messages

[Probe catalog](../messages/README.md) · [Capability matrix](../../CAPABILITIES.md#local-basalt-deployments) · [Research appendix](../../RESEARCH.md#kv-cache-revalidation)

**Direct Basalt loaded deferred functions and kept the prefix.** The
real search and lookup used the exact hidden argument. Cache reads
covered 93.9–94.3% of input in four loading turns, including two where
the function was first declared after search. Only the absent-definition
prime matched. Shortening or padding an unrevealed description had no
effect on direct input size.

**Bifrost exposed the description with only a plain name.** The exact
eager prime matched in both trials. Sending the definition only after
search produced correct calls with zero reported reads. Both routes
reused the expanded definition on the next turn and returned the right
shipment code. The gateway [dispatcher](../messages/dispatch_cache.md)
passed once. Its other trial failed the initial search control.

**Prior thinking was usually visible on the direct route.** In the main
survey Qwen recovered the synthetic code twice in each of the text,
declared-tool and tool-call scenarios. All six gateway attempts missed
the code after passing their controls. Only the synthetic marker was
scored. No reasoning content appears in this report.

## Independent repeat

At 14:30:39 UTC, seed `66840657861558` repeated six checks. The direct
text-only case passed once. Both direct cases involving tools passed
twice each. Across both batches, that gives 11/12 correct recalls
directly and 0/12 via Bifrost. In each batch one gateway dispatcher
control produced two calls instead of the required single search.
The successful dispatcher trials reported 1,840/1,981 and 1,839/1,974
cached input tokens. The direct retry control missed once per batch.

The separate deferred-name check passed twice directly and missed
twice through Bifrost in the repeat. The main survey counts below
retain the first batch. See the [appendix](../../RESEARCH.md#qwen38-flash-next-on-basalt-v0120)
and [Responses checks](2026-12-31-qwen38-flash-next-responses.md).

## Survey coverage

`direct` reached Basalt v0.12.0. `default` used Bifrost v1.6.6.
The client used `/v1/messages` directly and `/anthropic/v1/messages`
through Bifrost. Counters are reported cache reads over total input,
including cache creation. No explicit cache breakpoint was supplied. This run supersedes any earlier cache measurements.

Started 14:26:49 UTC, seed `85157568355980` · 2 trials per route · Temperature 0 · Default output limit 2,048 tokens

[Verdict rules](../README.md#reading-the-results) · Counts show successful trials.

- `direct` requested `Qwen3.8-Flash-Next` · Reasoning in `thinking`
- `default` requested `Qwen3.8-Flash-Next` · Reasoning in `thinking`

| Route | supported | not_observed | rejected | inconclusive |
| --- | --- | --- | --- | --- |
| `direct` | 40 | 3 | 0 | 2 |
| `default` | 24 | 17 | 1 | 3 |

**Different verdicts** · [`reference_visibility`](../messages/reference_visibility.md), [`reference_selection`](../messages/reference_selection.md), [`reference_result`](../messages/reference_result.md), [`reference_cache`](../messages/reference_cache.md), [`reference_late_cache`](../messages/reference_late_cache.md), [`reference_prefix_cache`](../messages/reference_prefix_cache.md), [`reference_cost`](../messages/reference_cost.md), [`dispatch_cache`](../messages/dispatch_cache.md), [`output_limit`](../output_limit.md), [`output_budget`](../output_budget.md), [`stop_sequence`](../messages/stop_sequence.md), [`identical_cache`](../identical_cache.md), [`deferred_tool_cache`](../deferred_tool_cache.md), [`replay_text_thinking`](../messages/replay_text_thinking.md), [`replay_declared_thinking`](../messages/replay_declared_thinking.md), [`replay_tool_thinking`](../messages/replay_tool_thinking.md), [`tool_choice_required`](../messages/tool_choice_required.md), [`parallel_tool_calls`](../messages/parallel_tool_calls.md)

## Probe results

| Probe | direct | default |
| --- | --- | --- |
| [`text`](../text.md) | supported (2/2) | supported (2/2) |
| [`reference_visibility`](../messages/reference_visibility.md) | supported (2/2) | inconclusive (0/2) |
| [`reference_selection`](../messages/reference_selection.md) | supported (2/2) | not_observed (0/2) |
| [`reference_result`](../messages/reference_result.md) | supported (2/2) | not_observed (0/2) |
| [`reference_cache`](../messages/reference_cache.md) | supported (2/2) | not_observed (0/2) |
| [`reference_late_cache`](../messages/reference_late_cache.md) | supported (2/2) | not_observed (0/2) |
| [`reference_continuation_cache`](../messages/reference_continuation_cache.md) | supported (2/2) | supported (2/2) |
| [`reference_prefix_cache`](../messages/reference_prefix_cache.md) | supported (2/2) | not_observed (0/2) |
| [`reference_cost`](../messages/reference_cost.md) | supported (2/2) | not_observed (0/2) |
| [`dispatch_cache`](../messages/dispatch_cache.md) | supported (2/2) | inconclusive (1/2) |
| [`history_user`](../history_user.md) | supported (2/2) | supported (2/2) |
| [`history_assistant`](../history_assistant.md) | supported (2/2) | supported (2/2) |
| [`initial_system`](../messages/initial_system.md) | supported (2/2) | supported (2/2) |
| [`response_schema`](../messages/response_schema.md) | supported (2/2) | supported (2/2) |
| [`output_limit`](../output_limit.md) | supported (2/2) | not_observed (0/2) |
| [`output_budget`](../output_budget.md) | supported (2/2) | not_observed (0/2) |
| [`late_system`](../messages/late_system.md) | supported (2/2) | supported (2/2) |
| [`stop_sequence`](../messages/stop_sequence.md) | supported (2/2) | not_observed (0/2) |
| [`prefix_cache`](../prefix_cache.md) | not_observed (0/2) | not_observed (0/2) |
| [`identical_cache`](../identical_cache.md) | inconclusive (1/2) | supported (2/2) |
| [`continuation_cache`](../continuation_cache.md) | supported (2/2) | supported (2/2) |
| [`stable_tool_cache`](../stable_tool_cache.md) | supported (2/2) | supported (2/2) |
| [`expanded_tool_cache`](../expanded_tool_cache.md) | not_observed (0/2) | not_observed (0/2) |
| [`deferred_tool_cache`](../deferred_tool_cache.md) | supported (2/2) | not_observed (0/2) |
| [`reasoning_default`](../messages/reasoning_default.md) | supported (2/2) | supported (2/2) |
| [`thinking_control`](../messages/thinking_control.md) | supported (2/2) | supported (2/2) |
| [`replay_text_thinking`](../messages/replay_text_thinking.md) | supported (2/2) | not_observed (0/2) |
| [`replay_declared_thinking`](../messages/replay_declared_thinking.md) | supported (2/2) | not_observed (0/2) |
| [`replay_tool_thinking`](../messages/replay_tool_thinking.md) | supported (2/2) | not_observed (0/2) |
| [`tool_names`](../tool_names.md) | supported (2/2) | supported (2/2) |
| [`tool_order`](../tool_order.md) | not_observed (0/2) | not_observed (0/2) |
| [`tool_description`](../tool_description.md) | supported (2/2) | supported (2/2) |
| [`tool_call`](../tool_call.md) | supported (2/2) | supported (2/2) |
| [`tool_schema_visibility`](../tool_schema_visibility.md) | supported (2/2) | supported (2/2) |
| [`tool_schema`](../tool_schema.md) | supported (2/2) | supported (2/2) |
| [`tool_schema_no_think`](../messages/tool_schema_no_think.md) | supported (2/2) | supported (2/2) |
| [`tool_result`](../tool_result.md) | supported (2/2) | supported (2/2) |
| [`assistant_call`](../assistant_call.md) | supported (2/2) | supported (2/2) |
| [`parallel_calls`](../parallel_calls.md) | supported (2/2) | supported (2/2) |
| [`reversed_results`](../reversed_results.md) | supported (2/2) | supported (2/2) |
| [`tool_choice_named`](../messages/tool_choice_named.md) | supported (2/2) | supported (2/2) |
| [`tool_choice_none`](../messages/tool_choice_none.md) | supported (2/2) | supported (2/2) |
| [`deferred_tool`](../deferred_tool.md) | inconclusive (1/2) | inconclusive (0/2) |
| [`tool_choice_required`](../messages/tool_choice_required.md) | supported (2/2) | rejected (0/2) |
| [`parallel_tool_calls`](../messages/parallel_tool_calls.md) | supported (2/2) | not_observed (0/2) |

## Reported tokens

Output rows show completion tokens for requests capped at 1 (`output_limit`) or 24 (`output_budget`).
Cache rows show cached/prompt tokens for the initial long prompt and its follow-up. A dash means a measurement is unavailable.

| Probe | Trial | direct | default |
| --- | --- | --- | --- |
| `reference_cache` | 1 | 0/1771 → 1838/1953 | — |
| `reference_cache` | 2 | 0/1769 → 1837/1957 | — |
| `reference_late_cache` | 1 | 0/1771 → 1849/1964 | 0/1770 → 0/1907 |
| `reference_late_cache` | 2 | 0/1770 → 1857/1970 | 0/1771 → 0/1906 |
| `reference_continuation_cache` | 1 | 314/1831 → 1881/1907 | 0/1839 → 1890/1916 |
| `reference_continuation_cache` | 2 | 314/1832 → 1882/1908 | 0/1840 → 1891/1917 |
| `dispatch_cache` | 1 | 0/1845 → 1910/2024 | — |
| `dispatch_cache` | 2 | 0/1846 → 1882/2003 | 0/1845 → 1840/1981 |
| `output_limit` | 1 | 1 | 16 |
| `output_limit` | 2 | 1 | 16 |
| `output_budget` | 1 | 24 | 24 |
| `output_budget` | 2 | 24 | 24 |
| `prefix_cache` | 1 | 0/1492 → 0/1492 | 0/1492 → 0/1492 |
| `prefix_cache` | 2 | 0/1493 → 0/1493 | 0/1495 → 0/1495 |
| `identical_cache` | 1 | 0/1493 → 1488/1493 | 0/1495 → 1490/1495 |
| `identical_cache` | 2 | — | 0/1493 → 1488/1493 |
| `continuation_cache` | 1 | 0/1491 → 1517/1540 | 0/1492 → 1487/1518 |
| `continuation_cache` | 2 | 0/1491 → 1517/1540 | 0/1491 → 1486/1517 |
| `stable_tool_cache` | 1 | 0/1740 → 1776/1815 | 0/1740 → 1735/1782 |
| `stable_tool_cache` | 2 | 0/1740 → 1762/1801 | 0/1739 → 1734/1781 |
| `expanded_tool_cache` | 1 | 0/1738 → 0/1855 | 0/1737 → 0/1831 |
| `expanded_tool_cache` | 2 | 0/1738 → 0/1880 | 0/1738 → 0/1830 |
| `deferred_tool_cache` | 1 | 0/1740 → 1769/1808 | 0/1742 → 0/1837 |
| `deferred_tool_cache` | 2 | 0/1741 → 1767/1806 | 0/1740 → 0/1834 |

## Search prefix comparison

Cached/input tokens for each prime → follow-up. Stable and changed calibrate reuse. The search trials prime without the function, with an altered description, then with an exact match.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | stable | 0/1808 → 1809/1906 | 0/1808 → 1809/1906 |
| 1 | changed | 0/1787 → 0/1907 | 0/1784 → 0/1904 |
| 1 | absent | 0/1695 → 1696/1886 | 0/1698 → 0/1896 |
| 1 | decoy | 0/1786 → 0/1888 | 0/1787 → 0/1896 |
| 1 | match | 0/1810 → 0/1890 | 0/1807 → 1808/1894 |
| 2 | stable | 0/1809 → 1810/1908 | 0/1808 → 1809/1907 |
| 2 | changed | 0/1785 → 0/1907 | 0/1786 → 0/1908 |
| 2 | absent | 0/1699 → 1700/1890 | 0/1697 → 0/1895 |
| 2 | decoy | 0/1787 → 0/1890 | 0/1784 → 0/1894 |
| 2 | match | 0/1808 → 0/1888 | 0/1808 → 1809/1895 |

## Deferred description cost

Cached/input tokens for short → padded descriptions, with the change in input tokens in parentheses. Compare an eager definition, a deferred definition with a plain name and a tool reference.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | eager | 0/454 → 0/710 (+256) | 0/450 → 0/706 (+256) |
| 1 | hidden | 0/342 → 335/342 (+0) | 443/450 → 699/706 (+256) |
| 1 | loaded | 0/435 → 0/691 (+256) | 0/440 → 0/696 (+256) |
| 2 | eager | 0/446 → 0/702 (+256) | 0/446 → 0/702 (+256) |
| 2 | hidden | 0/341 → 334/341 (+0) | 439/446 → 695/702 (+256) |
| 2 | loaded | 0/428 → 0/684 (+256) | 0/435 → 0/691 (+256) |

## Checks that did not pass

- `default` · `reference_visibility` · `inconclusive` · name alone does not reveal the token (all markers in text, no structured call) (control) · finish `stop`, calls 0
- `default` · `reference_selection` · `not_observed` · first alone · finish `stop`, calls 0
- `default` · `reference_result` · `not_observed` · only search visible before discovery · finish `stop`, calls 0
- `default` · `reference_cache` · `not_observed` · only search visible before discovery · finish `stop`, calls 0
- `default` · `reference_late_cache` · `not_observed` · call referenced tool and reuse the search prefix · finish `tool_calls`, calls 1
- `default` · `reference_prefix_cache` · `not_observed` · reuse match · finish `tool_calls`, calls 1
- `default` · `reference_cost` · `not_observed` · loaded padded · finish `stop`, calls 0
- `default` · `dispatch_cache` · `inconclusive` · request catalog search (control) · finish `tool_calls`, calls 2
- `default` · `output_limit` · `not_observed` · truncate at 1 · finish `stop`, calls 0
- `default` · `output_budget` · `not_observed` · truncate at 24 · finish `stop`, calls 0
- `default` · `stop_sequence` · `not_observed` · stop at delimiter · finish `stop`, calls 0
- `direct` · `prefix_cache` · `not_observed` · reuse at least half the original prompt · finish `stop`, calls 0
- `default` · `prefix_cache` · `not_observed` · reuse at least half the original prompt · finish `stop`, calls 0
- `direct` · `identical_cache` · `inconclusive` · read prefix (control) · finish `stop`, calls 0
- `direct` · `expanded_tool_cache` · `not_observed` · expected tool visibility and prefix reuse · finish `stop`, calls 0
- `default` · `expanded_tool_cache` · `not_observed` · expected tool visibility and prefix reuse · finish `stop`, calls 0
- `default` · `deferred_tool_cache` · `not_observed` · expected tool visibility and prefix reuse · finish `stop`, calls 0
- `default` · `replay_text_thinking` · `not_observed` · read code only in thinking · finish `stop`, calls 0
- `default` · `replay_declared_thinking` · `not_observed` · read code only in thinking · finish `stop`, calls 0
- `default` · `replay_tool_thinking` · `not_observed` · read code only in thinking · finish `stop`, calls 0
- `direct` · `tool_order` · `not_observed` · report a first · finish `stop`, calls 0
- `default` · `tool_order` · `not_observed` · report a first · finish `stop`, calls 0
- `direct` · `deferred_tool` · `inconclusive` · only eager name (control) · finish `stop`, calls 0
- `default` · `deferred_tool` · `not_observed` · hide only the deferred name · finish `stop`, calls 0, `inconclusive` · only eager name (control) · finish `stop`, calls 0
- `default` · `tool_choice_required` · `rejected` · force a function call (HTTP 400)
- `default` · `parallel_tool_calls` · `not_observed` · allow only one call · finish `tool_calls`, calls 2

## Repeat this check

Use [both connections](../../CONNECTIONS.md) and a new seed. Run one model
at a time. The following command generates synthetic data and uses no
application handlers.

```sh
uv run examples/probe.py --transport messages --model Qwen3.8-Flash-Next --env direct default --bifrost default --temperature 0 --max-tokens 2048 --timeout 600 --repeat 2 --markdown report.md --json report.json
```
