# Hy4.1-Flash on Basalt v0.12.0 · Responses

[Probe catalog](../responses/README.md) · [Findings and source excerpts](../../RESEARCH.md#hy41-flash-responses-probes) · [Chat Completions comparison](2026-12-31-hy41-flash.md)

`default` used Bifrost v1.6.6. `direct` connected to Basalt v0.12.0.
Both used `POST /v1/responses`. Full item replay worked on both routes.
The server rejected ID-only continuation. Client search introduced callable
functions on both routes. No cached tokens were reported on the turn
that loaded a new function.

This combines a 47-probe run and four focused batches for empty summaries,
late tools, mixed declarations and native search. All batches used the same
settings and passed both text baselines on both routes. Each row includes
both trials from its batch. The baseline row comes from the first batch.
The small sample measures this deployment on the recorded date.

Started 2026-12-31T13:04:45.383713+00:00 · Seed 375210 · 2 trials · Temperature 0.0 · Default output limit 2048 tokens

[Verdict rules](../README.md#reading-the-results) · Counts show successful trials.

- `default` requested `Hy4.1-Flash` · Reasoning in `reasoning.content`, `reasoning.summary`
- `direct` requested `Hy4.1-Flash` · Reasoning in `reasoning.content`, `reasoning.summary`

| Route | supported | not_observed | rejected | inconclusive |
| --- | --- | --- | --- | --- |
| `default` | 36 | 14 | 1 | 6 |
| `direct` | 38 | 11 | 1 | 7 |

**Different verdicts** · [`output_limit`](../output_limit.md), [`replay_declared_content`](../responses/replay_declared_content.md), [`tool_schema`](../tool_schema.md)

## Probe results

| Probe | default | direct |
| --- | --- | --- |
| [`text`](../text.md) | supported (2/2) | supported (2/2) |
| [`history_user`](../history_user.md) | supported (2/2) | supported (2/2) |
| [`history_assistant`](../history_assistant.md) | supported (2/2) | supported (2/2) |
| [`initial_system`](../initial_system.md) | supported (2/2) | supported (2/2) |
| [`initial_developer`](../initial_developer.md) | supported (2/2) | supported (2/2) |
| [`late_system`](../late_system.md) | supported (2/2) | supported (2/2) |
| [`late_developer`](../late_developer.md) | supported (2/2) | supported (2/2) |
| [`response_schema`](../responses/response_schema.md) | supported (2/2) | supported (2/2) |
| [`output_limit`](../output_limit.md) | not_observed (0/2) | supported (2/2) |
| [`output_budget`](../output_budget.md) | supported (2/2) | supported (2/2) |
| [`instructions`](../responses/instructions.md) | supported (2/2) | supported (2/2) |
| [`item_replay`](../responses/item_replay.md) | supported (2/2) | supported (2/2) |
| [`previous_response_id`](../responses/previous_response_id.md) | rejected (0/2) | rejected (0/2) |
| [`prefix_cache`](../prefix_cache.md) | not_observed (0/2) | not_observed (0/2) |
| [`identical_cache`](../identical_cache.md) | supported (2/2) | supported (2/2) |
| [`continuation_cache`](../continuation_cache.md) | supported (2/2) | supported (2/2) |
| [`stable_tool_cache`](../stable_tool_cache.md) | supported (2/2) | supported (2/2) |
| [`expanded_tool_cache`](../expanded_tool_cache.md) | not_observed (0/2) | not_observed (0/2) |
| [`deferred_tool_cache`](../deferred_tool_cache.md) | not_observed (0/2) | not_observed (0/2) |
| [`first_tool_cache`](../responses/first_tool_cache.md) | not_observed (0/2) | not_observed (0/2) |
| [`inline_tool_cache`](../responses/inline_tool_cache.md) | inconclusive (0/2) | inconclusive (0/2) |
| [`search_cache`](../responses/search_cache.md) | not_observed (0/2) | not_observed (0/2) |
| [`reasoning_default`](../responses/reasoning_default.md) | supported (2/2) | supported (2/2) |
| [`reasoning_effort`](../responses/reasoning_effort.md) | supported (2/2) | supported (2/2) |
| [`reasoning_summary`](../responses/reasoning_summary.md) | supported (2/2) | supported (2/2) |
| [`replay_text_content`](../responses/replay_text_content.md) | not_observed (0/2) | not_observed (0/2) |
| [`replay_text_content_only`](../responses/replay_text_content_only.md) | not_observed (0/2) | not_observed (0/2) |
| [`replay_text_summary`](../responses/replay_text_summary.md) | not_observed (0/2) | not_observed (0/2) |
| [`replay_declared_content`](../responses/replay_declared_content.md) | not_observed (0/2) | supported (2/2) |
| [`replay_declared_content_only`](../responses/replay_declared_content_only.md) | inconclusive (1/2) | inconclusive (0/2) |
| [`replay_declared_summary`](../responses/replay_declared_summary.md) | supported (2/2) | supported (2/2) |
| [`replay_tool_content`](../responses/replay_tool_content.md) | inconclusive (0/2) | inconclusive (0/2) |
| [`replay_tool_content_only`](../responses/replay_tool_content_only.md) | inconclusive (1/2) | inconclusive (1/2) |
| [`replay_tool_summary`](../responses/replay_tool_summary.md) | inconclusive (0/2) | inconclusive (1/2) |
| [`tool_names`](../tool_names.md) | supported (2/2) | supported (2/2) |
| [`tool_order`](../tool_order.md) | not_observed (0/2) | not_observed (0/2) |
| [`tool_description`](../tool_description.md) | supported (2/2) | supported (2/2) |
| [`tool_call`](../tool_call.md) | supported (2/2) | supported (2/2) |
| [`tool_schema_visibility`](../tool_schema_visibility.md) | supported (2/2) | supported (2/2) |
| [`tool_schema`](../tool_schema.md) | not_observed (0/2) | inconclusive (1/2) |
| [`tool_schema_none`](../responses/tool_schema_none.md) | supported (2/2) | supported (2/2) |
| [`tool_result`](../tool_result.md) | supported (2/2) | supported (2/2) |
| [`assistant_call`](../assistant_call.md) | supported (2/2) | supported (2/2) |
| [`parallel_calls`](../parallel_calls.md) | supported (2/2) | supported (2/2) |
| [`reversed_results`](../reversed_results.md) | supported (2/2) | supported (2/2) |
| [`tool_choice_named`](../tool_choice_named.md) | supported (2/2) | supported (2/2) |
| [`tool_choice_none`](../tool_choice_none.md) | inconclusive (1/2) | inconclusive (1/2) |
| [`deferred_tool`](../deferred_tool.md) | not_observed (0/2) | not_observed (0/2) |
| [`additional_tools`](../responses/additional_tools.md) | supported (2/2) | supported (2/2) |
| [`search_visibility`](../responses/search_visibility.md) | supported (2/2) | supported (2/2) |
| [`search_call`](../responses/search_call.md) | supported (2/2) | supported (2/2) |
| [`search_initiate`](../responses/search_initiate.md) | supported (2/2) | supported (2/2) |
| [`search_result`](../responses/search_result.md) | supported (2/2) | supported (2/2) |
| [`additional_tools_mixed`](../responses/additional_tools_mixed.md) | not_observed (0/2) | not_observed (0/2) |
| [`additional_tool_result`](../responses/additional_tool_result.md) | supported (2/2) | supported (2/2) |
| [`tool_choice_required`](../responses/tool_choice_required.md) | supported (2/2) | supported (2/2) |
| [`parallel_tool_calls`](../responses/parallel_tool_calls.md) | supported (2/2) | supported (2/2) |

## Reported tokens

Output rows show completion tokens for requests capped at 1 (`output_limit`) or 24 (`output_budget`).
Cache rows show cached/prompt tokens for the initial long prompt and its follow-up. A dash means a measurement is unavailable.

| Probe | Trial | default | direct |
| --- | --- | --- | --- |
| `output_limit` | 1 | 16 | 1 |
| `output_limit` | 2 | 16 | 1 |
| `output_budget` | 1 | 24 | 24 |
| `output_budget` | 2 | 24 | 24 |
| `prefix_cache` | 1 | 0/1457 → 0/1457 | 0/1456 → 0/1456 |
| `prefix_cache` | 2 | 0/1456 → 0/1456 | 0/1457 → 0/1457 |
| `identical_cache` | 1 | 0/1455 → 1454/1455 | 0/1456 → 1455/1456 |
| `identical_cache` | 2 | 0/1456 → 1455/1456 | 0/1456 → 1455/1456 |
| `continuation_cache` | 1 | 0/1453 → 1452/1477 | 0/1453 → 1452/1477 |
| `continuation_cache` | 2 | 0/1454 → 1453/1478 | 0/1454 → 1453/1478 |
| `stable_tool_cache` | 1 | 0/1606 → 1605/1646 | 0/1604 → 1631/1668 |
| `stable_tool_cache` | 2 | 0/1606 → 1605/1646 | 0/1604 → 1643/1680 |
| `expanded_tool_cache` | 1 | 0/1607 → 0/1688 | 0/1609 → 0/1759 |
| `expanded_tool_cache` | 2 | 0/1607 → 0/1687 | 0/1607 → 0/1715 |
| `deferred_tool_cache` | 1 | 0/1606 → 0/1684 | 0/1606 → 0/1720 |
| `deferred_tool_cache` | 2 | 0/1607 → 0/1685 | 0/1605 → 0/1716 |
| `first_tool_cache` | 1 | 0/1454 → 0/1645 | 0/1454 → 0/1776 |
| `first_tool_cache` | 2 | 0/1452 → 0/1643 | 0/1453 → 0/1767 |
| `inline_tool_cache` | 1 | 0/1604 → 1603/1644 | 0/1606 → 1637/1674 |
| `inline_tool_cache` | 2 | 0/1604 → 1603/1644 | 0/1605 → 1702/1738 |
| `search_cache` | 1 | 0/1675 → 0/1867 | 0/1676 → 0/1928 |
| `search_cache` | 2 | 0/1675 → 0/1891 | 0/1679 → 0/1956 |

## Checks that did not pass

For `search_cache` the discovered call matched on all four trials. The
failed condition was the required gain in cached tokens. For
`inline_tool_cache` both routes reported reuse, but the answers did not
establish visibility of both names alongside the reference label.

- `default` · `output_limit` · `not_observed` · truncate at 1 · finish `length`, calls 0
- `default` · `previous_response_id` · `rejected` · recall via previous_response_id (HTTP 400)
- `direct` · `previous_response_id` · `rejected` · recall via previous_response_id (HTTP 400)
- `default` · `prefix_cache` · `not_observed` · reuse at least half the original prompt · finish `stop`, calls 0
- `direct` · `prefix_cache` · `not_observed` · reuse at least half the original prompt · finish `stop`, calls 0
- `default` · `expanded_tool_cache` · `not_observed` · expected tool visibility and prefix reuse · finish `stop`, calls 0
- `direct` · `expanded_tool_cache` · `not_observed` · expected tool visibility and prefix reuse · finish `stop`, calls 0
- `default` · `deferred_tool_cache` · `not_observed` · expected tool visibility and prefix reuse · finish `stop`, calls 0
- `direct` · `deferred_tool_cache` · `not_observed` · expected tool visibility and prefix reuse · finish `stop`, calls 0
- `default` · `first_tool_cache` · `not_observed` · expected tool visibility and prefix reuse · finish `stop`, calls 0
- `direct` · `first_tool_cache` · `not_observed` · expected tool visibility and prefix reuse · finish `stop`, calls 0
- `default` · `inline_tool_cache` · `inconclusive` · expected tool visibility and prefix reuse (insufficient evidence) · finish `stop`, calls 0
- `direct` · `inline_tool_cache` · `inconclusive` · expected tool visibility and prefix reuse (insufficient evidence) · finish `stop`, calls 0
- `default` · `search_cache` · `not_observed` · call the newly discovered function · finish `tool_calls`, calls 1
- `direct` · `search_cache` · `not_observed` · call the newly discovered function · finish `tool_calls`, calls 1
- `default` · `replay_text_content` · `not_observed` · read code only in content · finish `stop`, calls 0
- `direct` · `replay_text_content` · `not_observed` · read code only in content · finish `stop`, calls 0
- `default` · `replay_text_content_only` · `not_observed` · read code only in content_only · finish `stop`, calls 0
- `direct` · `replay_text_content_only` · `not_observed` · read code only in content_only · finish `stop`, calls 0
- `default` · `replay_text_summary` · `not_observed` · read code only in summary · finish `stop`, calls 0
- `direct` · `replay_text_summary` · `not_observed` · read code only in summary · finish `stop`, calls 0
- `default` · `replay_declared_content` · `not_observed` · read code only in content · finish `stop`, calls 0
- `default` · `replay_declared_content_only` · `not_observed` · read code only in content_only · finish `tool_calls`, calls 1
- `direct` · `replay_declared_content_only` · `inconclusive` · ordinary text code (control) · finish `tool_calls`, calls 1, `inconclusive` · ordinary text code (control) · finish `stop`, calls 0
- `default` · `replay_tool_content` · `not_observed` · read code only in content · finish `stop`, calls 0, `inconclusive` · ordinary text code (control) · finish `stop`, calls 0
- `direct` · `replay_tool_content` · `inconclusive` · ordinary text code (control) · finish `stop`, calls 0, `inconclusive` · ordinary text code (control) · finish `tool_calls`, calls 1
- `default` · `replay_tool_content_only` · `inconclusive` · ordinary text code (control) · finish `tool_calls`, calls 1
- `direct` · `replay_tool_content_only` · `inconclusive` · ordinary text code (control) · finish `stop`, calls 0
- `default` · `replay_tool_summary` · `inconclusive` · ordinary text code (control) · finish `tool_calls`, calls 1, `not_observed` · read code only in summary · finish `stop`, calls 0
- `direct` · `replay_tool_summary` · `inconclusive` · ordinary text code (control) · finish `tool_calls`, calls 1
- `default` · `tool_order` · `not_observed` · report a first · finish `stop`, calls 0
- `direct` · `tool_order` · `not_observed` · report a first · finish `stop`, calls 0
- `default` · `tool_schema` · `not_observed` · call with schema-only arguments (all markers in text, no structured call) · finish `stop`, calls 0
- `direct` · `tool_schema` · `not_observed` · call with schema-only arguments (all markers in text, no structured call) · finish `stop`, calls 0
- `default` · `tool_choice_none` · `not_observed` · disable calls · finish `stop`, calls 0
- `direct` · `tool_choice_none` · `not_observed` · disable calls · finish `stop`, calls 0
- `default` · `deferred_tool` · `not_observed` · hide only the deferred name · finish `stop`, calls 0
- `direct` · `deferred_tool` · `not_observed` · hide only the deferred name · finish `stop`, calls 0
- `default` · `additional_tools_mixed` · `not_observed` · late function alongside upfront function · finish `stop`, calls 0
- `direct` · `additional_tools_mixed` · `not_observed` · late function alongside upfront function · finish `stop`, calls 0

## Repeat the comparison

From `packages/llm-client` with [both connections](../../CONNECTIONS.md)
configured, use a fresh seed for cache tests.

```sh
uv run examples/probe.py --transport responses --env default direct --temperature 0 --max-tokens 2048 --repeat 2 --markdown responses.md --json responses.json
```

For matched synthetic labels, add `--seed 375210`. A reused seed may warm
the cache. The probe requesting `previous_response_id` explicitly enables
storage for synthetic data. No application handlers run.
