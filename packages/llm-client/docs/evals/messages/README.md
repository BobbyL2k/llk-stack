# Inspect a Messages route

[All transports](../README.md) · [Client](../../PROVIDERS.md#messages) · [Hy4.1-Flash](../results/2026-12-31-hy41-flash-messages.md) · [Qwen3.8-Flash-Next](../results/2026-12-31-qwen38-flash-next-messages.md) · [Muse-Glimmer-1.5](../results/2026-12-31-muse-glimmer-15-messages.md)

Run from the package directory. Use a server root or a base ending in
`/v1`. Here `default` is a Bifrost connection and `direct` points at Basalt.
`--bifrost default` adds the Anthropic integration prefix for that connection
alone. Omit it if the configured base already contains `/anthropic`.

```sh
uv run examples/probe.py --transport messages --list
uv run examples/probe.py --transport messages --env direct --only reference_result reference_cache
uv run examples/probe.py --transport messages --env direct default --bifrost default --only reference_late_cache reference_continuation_cache --temperature 0 --repeat 2 --markdown discovery.md
uv run examples/probe.py --transport messages --env direct default --bifrost default --temperature 0 --repeat 2 --markdown messages.md --json messages.json
```

On a multi-model server, [select one model per run](../../CONNECTIONS.md#messages-and-model-switching)
and finish all of its requests before switching.

All 45 probes use the same [Messages client](../../../src/llk_stack/llm_client/backends/messages.py).
A complete pass sends 101 sequential model requests per route per trial
when all steps run. `--only` still includes the exact-answer baseline.
A failed prerequisite stops that attempt. No tool handlers run.

## Measuring prefix reuse

Messages reports uncached input, cache reads and cache creation separately.
The report shows cache reads divided by total input, which sums all three
categories. An absent read counter stays unknown. A hit can include tokens
generated after the first prompt.

For discovery and placement, use a unique long prefix per connection and
trial. Require at least 1,024 initial tokens with at most 20% already cached.
A clear hit reads at least 80% of that initial size. A clear miss reads at
most 20%. Intermediate readings, invalid counters and incorrect lookup
calls are inconclusive. These checks use automatic caching with no explicit
breakpoint. The six general cache tests use their original half-prompt
increase threshold for comparison across transports.

Use a fresh seed and run one survey per worker at a time. Read
[reference_cache](reference_cache.md) with [reference_visibility](reference_visibility.md)
and [reference_prefix_cache](reference_prefix_cache.md). A large hit on an
already visible tool cannot demonstrate deferred loading. The
[dispatcher](dispatch_cache.md) is an independent application-level control.
The [post-lookup check](reference_continuation_cache.md) moves the long
span into the definition itself to measure reuse on the next turn.

## Reading the wire

The [probe profile](../../../src/llk_stack/llm_client/profiles/probe_messages.py)
permits synthetic histories and unexpected calls. The client groups parts
by role, maps `tool_use` to completed calls and sends results as user
content linked by `tool_use_id`. The report uses the shared `tool_calls`
finish label. A native `max_tokens` stop maps to `length`. Thinking and
redacted blocks stay out of the answer. Reports exclude request bodies,
keys, URLs, call IDs, argument values, signatures and reasoning text.
See [verdict rules](../README.md#reading-the-results).

## Probe catalog

### Context and output

- [`text`](../text.md) — Generate an exact visible answer
- [`history_user`](../history_user.md) — Recall a prior user message
- [`history_assistant`](../history_assistant.md) — Recall a prior assistant message
- [`initial_system`](initial_system.md) — Read the initial system instruction
- [`response_schema`](response_schema.md) — Return a schema-only JSON key and value
- [`output_limit`](../output_limit.md) — Honor a one-token output limit
- [`output_budget`](../output_budget.md) — Honor a 24-token output limit
- [`late_system`](late_system.md) — Read a system instruction after a user turn
- [`stop_sequence`](stop_sequence.md) — Honor and report the matching stop sequence

### Discovery and placement

- [`reference_visibility`](reference_visibility.md) — Read a hidden description only via a tool reference
- [`reference_selection`](reference_selection.md) — Load only the selected definitions from a catalog
- [`reference_result`](reference_result.md) — Complete a real lookup via a tool reference
- [`reference_cache`](reference_cache.md) — Load a deferred tool on a real search and reuse the prefix
- [`reference_late_cache`](reference_late_cache.md) — Declare and load a new tool after search with prefix reuse
- [`reference_continuation_cache`](reference_continuation_cache.md) — Reuse the loaded definition after returning a lookup result
- [`reference_prefix_cache`](reference_prefix_cache.md) — Keep the referenced function out of the original prefix
- [`reference_cost`](reference_cost.md) — Pay for a single definition only after loading it
- [`dispatch_cache`](dispatch_cache.md) — Reuse the prefix with an application-managed dispatcher

### General cache behavior

- [`prefix_cache`](../prefix_cache.md) — Reuse a long prefix after the suffix changes
- [`identical_cache`](../identical_cache.md) — Reuse an identical request
- [`continuation_cache`](../continuation_cache.md) — Reuse the previous turn after generation
- [`stable_tool_cache`](../stable_tool_cache.md) — Reuse a fork with the same tools
- [`expanded_tool_cache`](../expanded_tool_cache.md) — Reuse a fork after adding an eager tool
- [`deferred_tool_cache`](../deferred_tool_cache.md) — Keep an added tool hidden and reuse the fork

### Thinking and replay

- [`reasoning_default`](reasoning_default.md) — Return reasoning separately by default
- [`thinking_control`](thinking_control.md) — Switch thinking on and off
- [`replay_text_thinking`](replay_text_thinking.md) — Recall thinking from a text turn
- [`replay_declared_thinking`](replay_declared_thinking.md) — Recall thinking with an unused tool declared
- [`replay_tool_thinking`](replay_tool_thinking.md) — Recall thinking from a tool turn

### Tools and results

- [`tool_names`](../tool_names.md) — Recover both hidden tool names
- [`tool_order`](../tool_order.md) — Follow both declaration orders
- [`tool_description`](../tool_description.md) — Read a marker only in the description
- [`tool_call`](../tool_call.md) — Emit a structured call with an opaque name
- [`tool_schema_visibility`](../tool_schema_visibility.md) — Read a required parameter and enum without calling
- [`tool_schema`](../tool_schema.md) — Use an opaque argument key and enum value
- [`tool_schema_no_think`](tool_schema_no_think.md) — Call with schema-only arguments with thinking disabled
- [`tool_result`](../tool_result.md) — Resume a real call with a synthetic result
- [`assistant_call`](../assistant_call.md) — Read text and arguments from one assistant turn
- [`parallel_calls`](../parallel_calls.md) — Request two distinct calls in one response
- [`reversed_results`](../reversed_results.md) — Match reversed replies to their call IDs
- [`tool_choice_named`](tool_choice_named.md) — Force the backup function with tool_choice
- [`tool_choice_none`](tool_choice_none.md) — Prevent a requested call with tool_choice
- [`deferred_tool`](../deferred_tool.md) — Hide one of two definitions
- [`tool_choice_required`](tool_choice_required.md) — Require a call despite a request for text
- [`parallel_tool_calls`](parallel_tool_calls.md) — Limit a parallel request to a single call
