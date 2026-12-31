# Muse-Glimmer-1.5 on Basalt v0.12.0 · Messages

[Probe catalog](../messages/README.md) · [Capability matrix](../../CAPABILITIES.md#local-basalt-deployments) · [Research appendix](../../RESEARCH.md#kv-cache-revalidation)

**Direct Basalt kept the search prefix while loading a lookup.** In both
trials the model selected the requested definitions, called the new
function with its hidden token and returned the result. Cache reads on
the loading turn covered 95.3–95.5% of input. Only the prime without
the function matched the search prefix.

**The Bifrost route matched the eager definition.** The plain-name
control exposed the secret twice. Delaying the declaration until
search yielded correct calls with zero reads. In the separate
[continuation test](../messages/reference_continuation_cache.md), both
routes reused the new definition on the following turn. The
[fixed dispatcher](../messages/dispatch_cache.md) passed on both routes.

The model returned thinking even when asked to disable it. Neither
route reliably passed the exact-answer controls for changing a suffix
or repeating an identical prompt. See the [Responses comparison](2026-12-31-muse-glimmer-15-responses.md)
for a separate test of late roles.

## Survey coverage

`direct` reached Basalt v0.12.0. `default` used Bifrost v1.6.6.
The client used `/v1/messages` directly and `/anthropic/v1/messages`
through Bifrost. Counters are reported cache reads over total input,
including cache creation. No explicit cache breakpoint was supplied.

The `reference_continuation_cache` row comes from a separate run at
14:38:12 UTC, seed `145630274480854`. Both baselines passed. The initial
1,400-word test left the original 686-token search above 30% of the
expanded input. The probe requires at most 20%. Using 3,032 words
brought that share below 18% without changing any threshold.
The original inconclusive readings are excluded. The extra suffix and
identical-retry checks were still inconclusive on each route. This run supersedes any earlier cache measurements.

Started 14:31:30 UTC, seed `184808732464090` · 2 trials per route · Temperature 0 · Default output limit 2,048 tokens

[Verdict rules](../README.md#reading-the-results) · Counts show successful trials.

- `direct` requested `Muse-Glimmer-1.5` · Reasoning in `thinking`
- `default` requested `Muse-Glimmer-1.5` · Reasoning in `thinking`

| Route | supported | not_observed | rejected | inconclusive |
| --- | --- | --- | --- | --- |
| `direct` | 35 | 4 | 0 | 6 |
| `default` | 21 | 18 | 1 | 5 |

**Different verdicts** · [`reference_visibility`](../messages/reference_visibility.md), [`reference_selection`](../messages/reference_selection.md), [`reference_result`](../messages/reference_result.md), [`reference_cache`](../messages/reference_cache.md), [`reference_late_cache`](../messages/reference_late_cache.md), [`reference_prefix_cache`](../messages/reference_prefix_cache.md), [`reference_cost`](../messages/reference_cost.md), [`output_limit`](../output_limit.md), [`output_budget`](../output_budget.md), [`stop_sequence`](../messages/stop_sequence.md), [`deferred_tool_cache`](../deferred_tool_cache.md), [`replay_text_thinking`](../messages/replay_text_thinking.md), [`replay_declared_thinking`](../messages/replay_declared_thinking.md), [`deferred_tool`](../deferred_tool.md), [`tool_choice_required`](../messages/tool_choice_required.md), [`parallel_tool_calls`](../messages/parallel_tool_calls.md)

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
| [`dispatch_cache`](../messages/dispatch_cache.md) | supported (2/2) | supported (2/2) |
| [`history_user`](../history_user.md) | supported (2/2) | supported (2/2) |
| [`history_assistant`](../history_assistant.md) | supported (2/2) | supported (2/2) |
| [`initial_system`](../messages/initial_system.md) | supported (2/2) | supported (2/2) |
| [`response_schema`](../messages/response_schema.md) | supported (2/2) | supported (2/2) |
| [`output_limit`](../output_limit.md) | supported (2/2) | not_observed (0/2) |
| [`output_budget`](../output_budget.md) | supported (2/2) | not_observed (0/2) |
| [`late_system`](../messages/late_system.md) | supported (2/2) | supported (2/2) |
| [`stop_sequence`](../messages/stop_sequence.md) | supported (2/2) | not_observed (0/2) |
| [`prefix_cache`](../prefix_cache.md) | inconclusive (0/2) | inconclusive (0/2) |
| [`identical_cache`](../identical_cache.md) | inconclusive (1/2) | inconclusive (1/2) |
| [`continuation_cache`](../continuation_cache.md) | supported (2/2) | supported (2/2) |
| [`stable_tool_cache`](../stable_tool_cache.md) | supported (2/2) | supported (2/2) |
| [`expanded_tool_cache`](../expanded_tool_cache.md) | not_observed (0/2) | not_observed (0/2) |
| [`deferred_tool_cache`](../deferred_tool_cache.md) | supported (2/2) | not_observed (0/2) |
| [`reasoning_default`](../messages/reasoning_default.md) | supported (2/2) | supported (2/2) |
| [`thinking_control`](../messages/thinking_control.md) | not_observed (0/2) | not_observed (0/2) |
| [`replay_text_thinking`](../messages/replay_text_thinking.md) | inconclusive (1/2) | not_observed (0/2) |
| [`replay_declared_thinking`](../messages/replay_declared_thinking.md) | inconclusive (0/2) | not_observed (0/2) |
| [`replay_tool_thinking`](../messages/replay_tool_thinking.md) | inconclusive (1/2) | inconclusive (0/2) |
| [`tool_names`](../tool_names.md) | supported (2/2) | supported (2/2) |
| [`tool_order`](../tool_order.md) | not_observed (0/2) | not_observed (0/2) |
| [`tool_description`](../tool_description.md) | supported (2/2) | supported (2/2) |
| [`tool_call`](../tool_call.md) | supported (2/2) | supported (2/2) |
| [`tool_schema_visibility`](../tool_schema_visibility.md) | inconclusive (1/2) | inconclusive (1/2) |
| [`tool_schema`](../tool_schema.md) | supported (2/2) | supported (2/2) |
| [`tool_schema_no_think`](../messages/tool_schema_no_think.md) | not_observed (0/2) | not_observed (0/2) |
| [`tool_result`](../tool_result.md) | supported (2/2) | supported (2/2) |
| [`assistant_call`](../assistant_call.md) | supported (2/2) | supported (2/2) |
| [`parallel_calls`](../parallel_calls.md) | supported (2/2) | supported (2/2) |
| [`reversed_results`](../reversed_results.md) | supported (2/2) | supported (2/2) |
| [`tool_choice_named`](../messages/tool_choice_named.md) | supported (2/2) | supported (2/2) |
| [`tool_choice_none`](../messages/tool_choice_none.md) | supported (2/2) | supported (2/2) |
| [`deferred_tool`](../deferred_tool.md) | supported (2/2) | not_observed (0/2) |
| [`tool_choice_required`](../messages/tool_choice_required.md) | supported (2/2) | rejected (0/2) |
| [`parallel_tool_calls`](../messages/parallel_tool_calls.md) | supported (2/2) | not_observed (0/2) |

## Reported tokens

Output rows show completion tokens for requests capped at 1 (`output_limit`) or 24 (`output_budget`).
Cache rows show cached/prompt tokens for the initial long prompt and its follow-up. A dash means a measurement is unavailable.

| Probe | Trial | direct | default |
| --- | --- | --- | --- |
| `reference_cache` | 1 | 0/2112 → 2261/2368 | — |
| `reference_cache` | 2 | 0/2112 → 2262/2373 | — |
| `reference_late_cache` | 1 | 0/2110 → 2258/2368 | 0/2113 → 0/2272 |
| `reference_late_cache` | 2 | 0/2111 → 2260/2372 | 0/2114 → 0/2275 |
| `reference_continuation_cache` | 1 | 757/3894 → 4009/4049 | 0/3875 → 3873/4002 |
| `reference_continuation_cache` | 2 | 757/3900 → 4021/4060 | 0/3881 → 3879/4006 |
| `dispatch_cache` | 1 | 0/2177 → 2412/2521 | 0/2177 → 2175/2337 |
| `dispatch_cache` | 2 | 0/2176 → 2409/2518 | 0/2178 → 2176/2338 |
| `output_limit` | 1 | 1 | 16 |
| `output_limit` | 2 | 1 | 16 |
| `output_budget` | 1 | 24 | 24 |
| `output_budget` | 2 | 24 | 24 |
| `prefix_cache` | 1 | 0/1584 → 0/1584 | 0/1585 → 0/1585 |
| `prefix_cache` | 2 | 0/1585 → 0/1585 | 0/1585 → 0/1585 |
| `identical_cache` | 1 | 0/1588 → 1587/1588 | — |
| `identical_cache` | 2 | — | 0/1585 → 1583/1585 |
| `continuation_cache` | 1 | 0/1584 → 1812/1830 | 0/1584 → 1582/1606 |
| `continuation_cache` | 2 | 0/1585 → 1815/1833 | 0/1583 → 1581/1605 |
| `stable_tool_cache` | 1 | 0/2086 → 2311/2345 | 0/2086 → 2084/2124 |
| `stable_tool_cache` | 2 | 0/2083 → 2305/2339 | 0/2084 → 2082/2122 |
| `expanded_tool_cache` | 1 | 0/2086 → 0/2414 | 0/2087 → 0/2163 |
| `expanded_tool_cache` | 2 | 0/2084 → 0/2343 | 0/2085 → 0/2164 |
| `deferred_tool_cache` | 1 | 0/2086 → 2322/2356 | 0/2085 → 0/2161 |
| `deferred_tool_cache` | 2 | 0/2079 → 2510/2544 | 0/2081 → 0/2159 |

## Search prefix comparison

Cached/input tokens for each prime → follow-up. Stable and changed calibrate reuse. The search trials prime without the function, with an altered description, then with an exact match.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | stable | 0/2160 → 2158/2272 | 0/2162 → 2160/2274 |
| 1 | changed | 0/2143 → 0/2274 | 0/2145 → 0/2276 |
| 1 | absent | 0/2076 → 2074/2266 | 0/2079 → 0/2268 |
| 1 | decoy | 0/2144 → 0/2267 | 0/2144 → 0/2266 |
| 1 | match | 0/2162 → 0/2266 | 0/2161 → 2159/2264 |
| 2 | stable | 0/2166 → 2164/2278 | 0/2166 → 2164/2278 |
| 2 | changed | 0/2146 → 0/2277 | 0/2147 → 0/2278 |
| 2 | absent | 0/2076 → 2074/2270 | 0/2077 → 0/2270 |
| 2 | decoy | 0/2146 → 0/2269 | 0/2147 → 0/2269 |
| 2 | match | 0/2167 → 0/2271 | 0/2166 → 2164/2269 |

## Deferred description cost

Cached/input tokens for short → padded descriptions, with the change in input tokens in parentheses. Compare an eager definition, a deferred definition with a plain name and a tool reference.

| Trial | Case | direct | default |
| --- | --- | --- | --- |
| 1 | eager | 0/830 → 0/1086 (+256) | 0/830 → 0/1086 (+256) |
| 1 | hidden | 0/743 → 741/743 (+0) | 828/830 → 1084/1086 (+256) |
| 1 | loaded | 0/823 → 0/1079 (+256) | 0/822 → 0/1078 (+256) |
| 2 | eager | 0/838 → 0/1094 (+256) | 0/834 → 0/1090 (+256) |
| 2 | hidden | 0/745 → 743/745 (+0) | 832/834 → 1088/1090 (+256) |
| 2 | loaded | 0/829 → 0/1085 (+256) | 0/826 → 0/1082 (+256) |

## Checks that did not pass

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
- `direct` · `prefix_cache` · `inconclusive` · reuse at least half the original prompt (insufficient evidence) · finish `stop`, calls 0
- `default` · `prefix_cache` · `inconclusive` · reuse at least half the original prompt (insufficient evidence) · finish `stop`, calls 0, `not_observed` · reuse at least half the original prompt · finish `stop`, calls 0
- `direct` · `identical_cache` · `inconclusive` · read prefix (control) · finish `stop`, calls 0
- `default` · `identical_cache` · `inconclusive` · read prefix (control) · finish `stop`, calls 0
- `direct` · `expanded_tool_cache` · `not_observed` · expected tool visibility and prefix reuse · finish `stop`, calls 0
- `default` · `expanded_tool_cache` · `not_observed` · expected tool visibility and prefix reuse · finish `stop`, calls 0
- `default` · `deferred_tool_cache` · `not_observed` · expected tool visibility and prefix reuse · finish `stop`, calls 0
- `direct` · `thinking_control` · `not_observed` · suppress reasoning · finish `stop`, calls 0
- `default` · `thinking_control` · `not_observed` · suppress reasoning · finish `stop`, calls 0
- `direct` · `replay_text_thinking` · `not_observed` · read code only in thinking · finish `stop`, calls 0
- `default` · `replay_text_thinking` · `not_observed` · read code only in thinking · finish `stop`, calls 0
- `direct` · `replay_declared_thinking` · `inconclusive` · ordinary text code (control) · finish `stop`, calls 0, `not_observed` · read code only in thinking · finish `stop`, calls 0
- `default` · `replay_declared_thinking` · `not_observed` · read code only in thinking · finish `stop`, calls 0
- `direct` · `replay_tool_thinking` · `not_observed` · read code only in thinking · finish `stop`, calls 0
- `default` · `replay_tool_thinking` · `inconclusive` · ordinary text code (control) · finish `stop`, calls 0, `not_observed` · read code only in thinking · finish `stop`, calls 0
- `direct` · `tool_order` · `not_observed` · report a first · finish `stop`, calls 0
- `default` · `tool_order` · `not_observed` · report a first · finish `stop`, calls 0
- `direct` · `tool_schema_visibility` · `not_observed` · read required key and enum value · finish `stop`, calls 0
- `default` · `tool_schema_visibility` · `not_observed` · read required key and enum value · finish `stop`, calls 0
- `direct` · `tool_schema_no_think` · `not_observed` · call with schema-only arguments · finish `tool_calls`, calls 1
- `default` · `tool_schema_no_think` · `not_observed` · call with schema-only arguments · finish `tool_calls`, calls 1
- `default` · `deferred_tool` · `not_observed` · hide only the deferred name · finish `stop`, calls 0
- `default` · `tool_choice_required` · `rejected` · force a function call (HTTP 400)
- `default` · `parallel_tool_calls` · `not_observed` · allow only one call · finish `tool_calls`, calls 2

## Repeat this check

Use [both connections](../../CONNECTIONS.md) and a new seed. Run one model
at a time. The following command generates synthetic data and uses no
application handlers.

```sh
uv run examples/probe.py --transport messages --model Muse-Glimmer-1.5 --env direct default --bifrost default --temperature 0 --max-tokens 2048 --timeout 600 --repeat 2 --markdown report.md --json report.json
```
