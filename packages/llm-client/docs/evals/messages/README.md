# Inspect a Messages route

[All transports](../README.md) · [Client](../../PROVIDERS.md#messages) · [Hy4.1-Flash](../results/2026-12-31-hy41-flash-messages.md) · [Qwen3.8-Flash-Next](../results/2026-12-31-qwen38-flash-next-messages.md) · [Muse-Glimmer-1.5](../results/2026-12-31-muse-glimmer-15-messages.md)

Run from the package directory. Use a server root or a base ending in
`/v1`. Here `default` is a Bifrost connection and `direct` points at Basalt.
`--bifrost default` adds the Anthropic integration prefix for that connection
alone. Omit it if the configured base already contains `/anthropic`.

```sh
uv run examples/probe.py --transport messages --list
uv run examples/probe.py --transport messages --connection direct --only reference_result reference_cache
uv run examples/probe.py --transport messages --connection direct default --bifrost default --only reference_late_cache reference_continuation_cache --temperature 0 --repeat 2 --markdown discovery.md
uv run examples/probe.py --transport messages --connection direct default --bifrost default --temperature 0 --repeat 2 --markdown messages.md --json messages.json
```

On a multi-model server, [select one model per run](../../CONNECTIONS.md#messages-and-model-switching)
and finish all of its requests before switching.

All 46 probes use the same [Messages client](../../../src/llk_stack/llm_client/backends/messages.py).
A complete pass sends 104 sequential model requests per route per trial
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

**Direct** means observed in the response. **Controlled** means supported
by contrasting requests. **Indirect** means inferred from a proxy such
as token counts. A miss alone cannot establish lack of support.
See [evidence strength](../README.md#probe-catalog) and
[profile recommendations](../../PROFILES.md).

### Context and output

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`text`](../text.md) | Generate an exact visible answer | Direct | One exact reply establishes the baseline. A miss blocks a profile for this route. |
| [`history_user`](../history_user.md) | Recall a prior user message | Direct | The earlier user label reached the answer. Longer histories can still be truncated. |
| [`history_assistant`](../history_assistant.md) | Recall a prior assistant message | Direct | The prior assistant label was readable. Its role may have been rewritten. |
| [`initial_system`](initial_system.md) | Read the initial system instruction | Direct | The initial label was visible. Test priority separately before relying on it. |
| [`response_schema`](response_schema.md) | Return a schema-only JSON key and value | Direct | Only the schema supplied the key and value. Validate other schemas and outputs locally. |
| [`output_limit`](../output_limit.md) | Honor a one-token output limit | Controlled | A full copy became a length stop at one reported token. Check for a minimum if counts exceed one. |
| [`output_budget`](../output_budget.md) | Honor a 24-token output limit | Controlled | The route reported exactly 24 tokens at truncation. This does not establish the maximum context. |
| [`late_system`](late_system.md) | Read a system instruction after a user turn | Direct | A system label following a user turn was readable. This does not test arbitrary placement or priority. |
| [`stop_sequence`](stop_sequence.md) | Honor and report the matching stop sequence | Controlled | The text, stop reason and reported delimiter matched. Other delimiters are untested. |

### Discovery and placement

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`reference_visibility`](reference_visibility.md) | Read a hidden description only via a tool reference | Controlled | Only the reference revealed the token after hiding. Inspect the name-only control for early exposure. |
| [`reference_selection`](reference_selection.md) | Load only the selected definitions from a catalog | Controlled | The model returned only the selected labels for three subsets. This is no access-control guarantee. |
| [`reference_result`](reference_result.md) | Complete a real lookup via a tool reference | Direct | A predeclared reference completed a real lookup. Late declaration follows a different path. |
| [`reference_late_result`](reference_late_result.md) | Complete a real lookup first declared after search | Direct | Search, late reference, call and result worked without cache requirements. Test predeclared hiding separately. |
| [`reference_cache`](reference_cache.md) | Load a deferred tool on a real search and reuse the prefix | Indirect | A hidden name, correct call and reported reuse coincided. Check description visibility separately. |
| [`reference_late_cache`](reference_late_cache.md) | Declare and load a new tool after search with prefix reuse | Indirect | A newly declared tool was called with reported reuse. Inspect the next turn before choosing late loading. |
| [`reference_continuation_cache`](reference_continuation_cache.md) | Reuse the loaded definition after returning a lookup result | Indirect | The final answer reused the expanded input with thinking disabled. Loading itself may still miss. |
| [`reference_prefix_cache`](reference_prefix_cache.md) | Keep the referenced function out of the original prefix | Indirect | Only the absent-definition prime hit. This suggests the initial prefix omitted the function. |
| [`reference_cost`](reference_cost.md) | Pay for a single definition only after loading it | Indirect | Input growth fit zero copies before loading and one after. This measures token cost, not secrecy. |
| [`dispatch_cache`](dispatch_cache.md) | Reuse the prefix with an application-managed dispatcher | Indirect | The fixed dispatcher got nested arguments with reported reuse. Native deferred calls may still fail. |

### General cache behavior

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`prefix_cache`](../prefix_cache.md) | Reuse a long prefix after the suffix changes | Indirect | Reported reads rose after one suffix edit. A miss can depend on cache granularity or eviction. |
| [`identical_cache`](../identical_cache.md) | Reuse an identical request | Indirect | An exact retry increased reported reads. A changed request may still miss. |
| [`continuation_cache`](../continuation_cache.md) | Reuse the previous turn after generation | Indirect | The next turn recalled the label with reported reuse. Check longer or tool-bearing turns separately. |
| [`stable_tool_cache`](../stable_tool_cache.md) | Reuse a fork with the same tools | Indirect | Use the unchanged fork as a control. A miss weakens conclusions about changing tools. |
| [`expanded_tool_cache`](../expanded_tool_cache.md) | Reuse a fork after adding an eager tool | Indirect | Both names were visible with reported reuse. Compare the unchanged fork before blaming placement. |
| [`deferred_tool_cache`](../deferred_tool_cache.md) | Keep an added tool hidden and reuse the fork | Indirect | Only the eager name appeared with reuse. Check hiding and invocation separately. |

### Thinking and replay

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`reasoning_default`](reasoning_default.md) | Return reasoning separately by default | Direct | A separate reasoning channel appeared. Its output name alone cannot select an input replay field. |
| [`thinking_control`](thinking_control.md) | Switch thinking on and off | Controlled | The enabled budget and disabled setting changed visible thinking. Other budgets are untested. |
| [`replay_text_thinking`](replay_text_thinking.md) | Recall thinking from a text turn | Controlled | Recall from unsigned thinking passed both controls for a plain text turn. Other histories need separate tests. |
| [`replay_declared_thinking`](replay_declared_thinking.md) | Recall thinking with an unused tool declared | Controlled | Recall from unsigned thinking passed both controls for a turn with an unused tool. Other histories need separate tests. |
| [`replay_tool_thinking`](replay_tool_thinking.md) | Recall thinking from a tool turn | Controlled | Recall from unsigned thinking passed both controls for a call with its result. Other histories need separate tests. |

### Tools and results

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`tool_names`](../tool_names.md) | Recover both hidden tool names | Direct | Both opaque names were readable. A miss may be a formatting error. Check structured calls too. |
| [`tool_order`](../tool_order.md) | Follow both declaration orders | Controlled | The reported order followed both permutations. This cannot locate definitions in the prompt. |
| [`tool_description`](../tool_description.md) | Read a marker only in the description | Direct | Only the description contained the label. A callable name alone would not establish this. |
| [`tool_call`](../tool_call.md) | Emit a structured call with an opaque name | Direct | The route emitted one structured no-argument call. Check arguments and results before binding handlers. |
| [`tool_schema_visibility`](../tool_schema_visibility.md) | Read a required parameter and enum without calling | Direct | The model copied the key and enum without a call. Compare tool_schema to isolate encoding problems. |
| [`tool_schema`](../tool_schema.md) | Use an opaque argument key and enum value | Direct | The structured call matched this schema. A grammar may have supplied the arguments. Validate locally. |
| [`tool_schema_no_think`](tool_schema_no_think.md) | Call with schema-only arguments with thinking disabled | Direct | A typed call succeeded with thinking disabled. Compare thinking_control to check the switch itself. |
| [`tool_result`](../tool_result.md) | Resume a real call with a synthetic result | Direct | A generated call continued with the exact result. Multiple pending IDs need a separate check. |
| [`assistant_call`](../assistant_call.md) | Read text and arguments from one assistant turn | Direct | Both labels survived replay together. This does not test generation of interleaved output. |
| [`parallel_calls`](../parallel_calls.md) | Request two distinct calls in one response | Direct | Two distinct calls arrived in one reply. This says nothing about safe concurrent execution. |
| [`reversed_results`](../reversed_results.md) | Match reversed replies to their call IDs | Controlled | The answers followed IDs across both result orders. Keep IDs and validate pending calls. |
| [`tool_choice_named`](tool_choice_named.md) | Force the backup function with tool_choice | Controlled | The backup displaced the preferred tool. Check returned names even when forcing a choice. |
| [`tool_choice_none`](tool_choice_none.md) | Prevent a requested call with tool_choice | Controlled | The call disappeared and the fallback matched. Inspect call counts if only the fallback text failed. |
| [`deferred_tool`](../deferred_tool.md) | Hide one of two definitions | Indirect | One name disappeared from the inventory. Omission alone cannot prove the schema was hidden. |
| [`tool_choice_required`](tool_choice_required.md) | Require a call despite a request for text | Controlled | A required call displaced a text answer. Validate arguments independently. |
| [`parallel_tool_calls`](parallel_tool_calls.md) | Limit a parallel request to a single call | Controlled | The setting reduced two calls to one. Still enforce any application limit locally. |
