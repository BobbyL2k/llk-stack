# Inspect a Responses route

[Client transport](../../PROVIDERS.md#responses) · [Connections](../../CONNECTIONS.md) · [Verdict rules](../README.md#reading-the-results)

See the [Hy4.1-Flash survey](../results/2026-12-31-hy41-flash-responses.md)
and [placement follow-up](../results/2026-12-31-hy41-flash-placement.md),
plus focused comparisons on [Qwen3.8-Flash-Next](../results/2026-12-31-qwen38-flash-next-responses.md)
and [Muse-Glimmer-1.5](../results/2026-12-31-muse-glimmer-15-responses.md).

Run from the `llm-client` package. The default CLI transport remains Chat Completions.

```sh
uv run examples/probe.py --transport responses --list
uv run examples/probe.py --transport responses --env direct --only item_replay additional_tools
uv run examples/probe.py --transport responses --env default direct --temperature 0 --repeat 2 --only search_hoist_cache search_schema_copies late_system_user_cache --markdown placement.md
uv run examples/probe.py --transport responses --env default direct --temperature 0 --repeat 2 --json responses.json --markdown responses.md
```

All 65 probes use real `Responses` sessions and the same deterministic
scoring and reports as the [Chat Completions probes](../README.md). A fully
successful pass sends 150 sequential model requests per route per repeat.
These calls can incur charges. The text baseline always runs first.
All inputs are synthetic and the suite never executes a function.

**Storage** · Only [ID continuation](previous_response_id.md) requests
`store=true`. It uses a synthetic parent and a follow-up carrying just its
ID and the new input. The other cases send `store=false`.

## How to read these checks

A message is an ordered `input` item with `input_text` or `output_text`
parts. Top-level `tools` holds flat function definitions. Every call is
its own `function_call` item. Its `call_id` links to a `function_call_output`.
The client normalizes a completed response containing calls to the
`tool_calls` finish used by the shared assertions. Visible answers exclude
reasoning, summaries and encrypted content.

The [probe profile](../../../src/llk_stack/llm_client/profiles/probe_responses.py)
allows synthetic call histories and experimental search items. Failed controls,
missing evidence and inconsistent repeats remain inconclusive. The JSON
contains step verdicts, response shapes and usage counts. It omits response
IDs, keys, URLs, prompts, generated arguments and reasoning text.

The placement probes test hypotheses. A `supported` verdict means the
observed behavior matches the named hypothesis. Hoisting, a duplicated
description and late roles that share a prefix can all be undesirable.
Use a fresh seed, run sequentially on an idle route and avoid concurrent
runs against a shared worker. The three placement probes plus the text
baseline take 27 requests per route per repeat when every step succeeds.

## Probe catalog

### Context, output and continuation

- [`text`](../text.md) — Generate an exact visible answer
- [`history_user`](../history_user.md) — Recall a prior user message
- [`history_assistant`](../history_assistant.md) — Recall a prior assistant message
- [`initial_system`](../initial_system.md) — Read the initial system instruction
- [`initial_developer`](../initial_developer.md) — Read the initial developer instruction
- [`late_system`](../late_system.md) — Read the late system instruction
- [`late_developer`](../late_developer.md) — Read the late developer instruction
- [`response_schema`](response_schema.md) — Return a schema-only JSON key and value
- [`output_limit`](../output_limit.md) — Honor a one-token output limit
- [`output_budget`](../output_budget.md) — Honor a 24-token output limit
- [`instructions`](instructions.md) — Read the top-level instructions field
- [`item_replay`](item_replay.md) — Continue by replaying output items
- [`previous_response_id`](previous_response_id.md) — Continue using only the previous response ID

### Cache reuse

- [`prefix_cache`](../prefix_cache.md) — Reuse a long prefix after the suffix changes
- [`identical_cache`](../identical_cache.md) — Reuse an identical request
- [`continuation_cache`](../continuation_cache.md) — Reuse the previous turn after generation
- [`stable_tool_cache`](../stable_tool_cache.md) — Reuse a fork with the same tools
- [`expanded_tool_cache`](../expanded_tool_cache.md) — Reuse a fork after adding an eager tool
- [`deferred_tool_cache`](../deferred_tool_cache.md) — Keep an added tool hidden and reuse the fork
- [`first_tool_cache`](first_tool_cache.md) — Expose the first function late and reuse the fork
- [`inline_tool_cache`](inline_tool_cache.md) — Expose a late additional_tools item and reuse the fork
- [`search_cache`](search_cache.md) — Reuse a long prefix when a real search loads a function

### Prompt placement

- [`late_system_user_cache`](late_system_user_cache.md) — Compare late system and user turns by prefix reuse
- [`search_hoist_cache`](search_hoist_cache.md) — Detect a searched function in the upfront prefix
- [`search_schema_copies`](search_schema_copies.md) — Detect two copies of a searched function description

### Reasoning and replay

- [`reasoning_default`](reasoning_default.md) — Return reasoning separately by default
- [`reasoning_effort`](reasoning_effort.md) — Switch reasoning with high and none
- [`reasoning_summary`](reasoning_summary.md) — Switch from reasoning content to summary
- [`replay_text_content`](replay_text_content.md) — Recall content from a text turn
- [`replay_text_content_only`](replay_text_content_only.md) — Recall content without an empty summary from a text turn
- [`replay_text_summary`](replay_text_summary.md) — Recall summary from a text turn
- [`replay_declared_content`](replay_declared_content.md) — Recall content with an unused tool declared
- [`replay_declared_content_only`](replay_declared_content_only.md) — Recall content without an empty summary with an unused tool declared
- [`replay_declared_summary`](replay_declared_summary.md) — Recall summary with an unused tool declared
- [`replay_tool_content`](replay_tool_content.md) — Recall content from a tool turn
- [`replay_tool_content_only`](replay_tool_content_only.md) — Recall content without an empty summary from a tool turn
- [`replay_tool_summary`](replay_tool_summary.md) — Recall summary from a tool turn

### Functions and discovery

- [`tool_names`](../tool_names.md) — Recover both hidden tool names
- [`tool_order`](../tool_order.md) — Follow both declaration orders
- [`tool_description`](../tool_description.md) — Read a marker only in the description
- [`tool_call`](../tool_call.md) — Emit a structured call with an opaque name
- [`tool_schema_visibility`](../tool_schema_visibility.md) — Read a required parameter and enum without calling
- [`tool_schema`](../tool_schema.md) — Use an opaque argument key and enum value
- [`tool_schema_none`](tool_schema_none.md) — Call with schema-only arguments under reasoning.effort none
- [`tool_result`](../tool_result.md) — Resume a real call with a synthetic result
- [`assistant_call`](../assistant_call.md) — Read text and arguments from one assistant turn
- [`parallel_calls`](../parallel_calls.md) — Request two distinct calls in one response
- [`reversed_results`](../reversed_results.md) — Match reversed replies to their call IDs
- [`tool_choice_named`](../tool_choice_named.md) — Force the backup function with tool_choice
- [`tool_choice_none`](../tool_choice_none.md) — Prevent a requested call with tool_choice
- [`deferred_tool`](../deferred_tool.md) — Hide one of two definitions
- [`additional_tools`](additional_tools.md) — Call a function in a later additional_tools item
- [`search_visibility`](search_visibility.md) — Read a schema inside tool_search_output
- [`search_call`](search_call.md) — Call a function supplied via tool_search_output
- [`search_initiate`](search_initiate.md) — Request a native client-executed tool search
- [`search_result`](search_result.md) — Follow a real search through to a function result
- [`additional_tools_mixed`](additional_tools_mixed.md) — Call a late function alongside an upfront function
- [`additional_tool_result`](additional_tool_result.md) — Complete a call to a newly added function
- [`tool_choice_required`](tool_choice_required.md) — Require a call despite a request for text
- [`parallel_tool_calls`](parallel_tool_calls.md) — Limit a parallel request to a single call

## Running probes in Python

```python
from llk_stack.llm_client.backends.responses import Responses
from llk_stack.llm_client.evals.responses import evaluate, select
from llk_stack.llm_client.profiles.probe_responses import ResponsesProbeProfile


async def survey(url: str, model: str, key: str):
    def open_client(profile: ResponsesProbeProfile):
        return Responses(base_url=url, model=model, api_key=key, profile=profile)

    return await evaluate(
        open_client,
        select(["instructions", "item_replay", "additional_tools"]),
        seed=42,
        repeat=2,
        cache_namespace="direct-responses",
    )
```

Choose a distinct cache namespace per route and transport. Use a fresh seed
for cold cache measurements. The [offline tests](../../../tests/test_response_evals.py)
cover the native wire shapes and simulate lost fields.

## Client-side tool loading

- [`client_visibility`](../client_visibility.md) — Read a client-expanded tool description
- [`client_call`](../client_call.md) — Call a client-expanded tool
- [`client_types`](../client_types.md) — Preserve argument types on a client-expanded call
- [`client_visibility_cache`](../client_visibility_cache.md) — Reuse the prefix while reading a client-expanded description
- [`client_cache`](../client_cache.md) — Reuse the prefix while loading a tool on the client
