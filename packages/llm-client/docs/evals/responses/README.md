# Inspect a Responses route

[Client transport](../../PROVIDERS.md#responses) · [Connections](../../CONNECTIONS.md) · [Verdict rules](../README.md#reading-the-results)

See the [Hy4.1-Flash survey](../results/2026-12-31-hy41-flash-responses.md)
and [placement follow-up](../results/2026-12-31-hy41-flash-placement.md),
plus focused comparisons on [Qwen3.8-Flash-Next](../results/2026-12-31-qwen38-flash-next-responses.md)
and [Muse-Glimmer-1.5](../results/2026-12-31-muse-glimmer-15-responses.md).

Run from the `llm-client` package. The default CLI transport remains Chat Completions.

```sh
uv run examples/probe.py --transport responses --list
uv run examples/probe.py --transport responses --connection direct --only item_replay additional_tools
uv run examples/probe.py --transport responses --connection default direct --temperature 0 --repeat 2 --only search_hoist_cache search_schema_copies late_system_user_cache --markdown placement.md
uv run examples/probe.py --transport responses --connection default direct --temperature 0 --repeat 2 --json responses.json --markdown responses.md
```

All 66 probes use real `Responses` sessions and the same deterministic
scoring and reports as the [Chat Completions probes](../README.md). A fully
successful pass sends 153 sequential model requests per route per repeat.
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

**Direct** means observed in the response. **Controlled** means supported
by contrasting requests. **Indirect** means inferred from a proxy such
as token counts. A miss alone cannot establish lack of support.
See [evidence strength](../README.md#probe-catalog) and
[profile recommendations](../../PROFILES.md).

### Context, output and continuation

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`text`](../text.md) | Generate an exact visible answer | Direct | One exact reply establishes the baseline. A miss blocks a profile for this route. |
| [`history_user`](../history_user.md) | Recall a prior user message | Direct | The earlier user label reached the answer. Longer histories can still be truncated. |
| [`history_assistant`](../history_assistant.md) | Recall a prior assistant message | Direct | The prior assistant label was readable. Its role may have been rewritten. |
| [`initial_system`](../initial_system.md) | Read the initial system instruction | Direct | The initial label was visible. Test priority separately before relying on it. |
| [`initial_developer`](../initial_developer.md) | Read the initial developer instruction | Direct | Developer text reached the answer. The route could have merged it with another role. |
| [`late_system`](../late_system.md) | Read the late system instruction | Direct | The late label survived. Its position and authority remain unknown. |
| [`late_developer`](../late_developer.md) | Read the late developer instruction | Direct | The late label survived. A user-role conversion could produce the same answer. |
| [`response_schema`](response_schema.md) | Return a schema-only JSON key and value | Direct | Only the schema supplied the key and value. Validate other schemas and outputs locally. |
| [`output_limit`](../output_limit.md) | Honor a one-token output limit | Controlled | A full copy became a length stop at one reported token. Check for a minimum if counts exceed one. |
| [`output_budget`](../output_budget.md) | Honor a 24-token output limit | Controlled | The route reported exactly 24 tokens at truncation. This does not establish the maximum context. |
| [`instructions`](instructions.md) | Read the top-level instructions field | Direct | The top-level label reached this response. Check later turns independently when using stored IDs. |
| [`item_replay`](item_replay.md) | Continue by replaying output items | Direct | A follow-up recalled the label from full replay. Tool or opaque reasoning items need separate checks. |
| [`previous_response_id`](previous_response_id.md) | Continue using only the previous response ID | Controlled | ID-only recall worked after a full replay control. Storage lifetime and consent remain application decisions. |

### Cache reuse

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`prefix_cache`](../prefix_cache.md) | Reuse a long prefix after the suffix changes | Indirect | Reported reads rose after one suffix edit. A miss can depend on cache granularity or eviction. |
| [`identical_cache`](../identical_cache.md) | Reuse an identical request | Indirect | An exact retry increased reported reads. A changed request may still miss. |
| [`continuation_cache`](../continuation_cache.md) | Reuse the previous turn after generation | Indirect | The next turn recalled the label with reported reuse. Check longer or tool-bearing turns separately. |
| [`stable_tool_cache`](../stable_tool_cache.md) | Reuse a fork with the same tools | Indirect | Use the unchanged fork as a control. A miss weakens conclusions about changing tools. |
| [`expanded_tool_cache`](../expanded_tool_cache.md) | Reuse a fork after adding an eager tool | Indirect | Both names were visible with reported reuse. Compare the unchanged fork before blaming placement. |
| [`deferred_tool_cache`](../deferred_tool_cache.md) | Keep an added tool hidden and reuse the fork | Indirect | Only the eager name appeared with reuse. Check hiding and invocation separately. |
| [`first_tool_cache`](first_tool_cache.md) | Expose the first function late and reuse the fork | Indirect | A first late function was visible with reuse. Mixing upfront and late tools needs its own check. |
| [`inline_tool_cache`](inline_tool_cache.md) | Expose a late additional_tools item and reuse the fork | Indirect | Both names and the label survived with reuse. Check a structured call before using mixed definitions. |
| [`search_cache`](search_cache.md) | Reuse a long prefix when a real search loads a function | Indirect | A real search led to the right call with reported reuse. Zero reads can accompany a correct call. |

### Prompt placement

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`late_system_user_cache`](late_system_user_cache.md) | Compare late system and user turns by prefix reuse | Indirect | Both role swaps reused the prefix under controls. This suggests similar rendering, never equal authority. |
| [`search_hoist_cache`](search_hoist_cache.md) | Detect a searched function in the upfront prefix | Indirect | Only the matching eager prime hit. A pass suggests hoisting and a risk to prefix reuse. |
| [`search_schema_copies`](search_schema_copies.md) | Detect two copies of a searched function description | Indirect | Token growth matched two copies. Budget for duplication without assuming exact prompt text. |

### Reasoning and replay

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`reasoning_default`](reasoning_default.md) | Return reasoning separately by default | Direct | A separate reasoning channel appeared. Its output name alone cannot select an input replay field. |
| [`reasoning_effort`](reasoning_effort.md) | Switch reasoning with high and none | Controlled | The requested effort changed visible reasoning. Internal computation and cost remain unknown. |
| [`reasoning_summary`](reasoning_summary.md) | Switch from reasoning content to summary | Controlled | The output changed from content to summary. Check summary replay before relying on it. |
| [`replay_text_content`](replay_text_content.md) | Recall content from a text turn | Controlled | Recall from content with an empty summary passed both controls for a plain text turn. Other histories need separate tests. |
| [`replay_text_content_only`](replay_text_content_only.md) | Recall content without an empty summary from a text turn | Controlled | Recall from content without summary passed both controls for a plain text turn. Other histories need separate tests. |
| [`replay_text_summary`](replay_text_summary.md) | Recall summary from a text turn | Controlled | Recall from a summary passed both controls for a plain text turn. Other histories need separate tests. |
| [`replay_declared_content`](replay_declared_content.md) | Recall content with an unused tool declared | Controlled | Recall from content with an empty summary passed both controls for a turn with an unused tool. Other histories need separate tests. |
| [`replay_declared_content_only`](replay_declared_content_only.md) | Recall content without an empty summary with an unused tool declared | Controlled | Recall from content without summary passed both controls for a turn with an unused tool. Other histories need separate tests. |
| [`replay_declared_summary`](replay_declared_summary.md) | Recall summary with an unused tool declared | Controlled | Recall from a summary passed both controls for a turn with an unused tool. Other histories need separate tests. |
| [`replay_tool_content`](replay_tool_content.md) | Recall content from a tool turn | Controlled | Recall from content with an empty summary passed both controls for a call with its result. Other histories need separate tests. |
| [`replay_tool_content_only`](replay_tool_content_only.md) | Recall content without an empty summary from a tool turn | Controlled | Recall from content without summary passed both controls for a call with its result. Other histories need separate tests. |
| [`replay_tool_summary`](replay_tool_summary.md) | Recall summary from a tool turn | Controlled | Recall from a summary passed both controls for a call with its result. Other histories need separate tests. |

### Functions and discovery

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`tool_names`](../tool_names.md) | Recover both hidden tool names | Direct | Both opaque names were readable. A miss may be a formatting error. Check structured calls too. |
| [`tool_order`](../tool_order.md) | Follow both declaration orders | Controlled | The reported order followed both permutations. This cannot locate definitions in the prompt. |
| [`tool_description`](../tool_description.md) | Read a marker only in the description | Direct | Only the description contained the label. A callable name alone would not establish this. |
| [`tool_call`](../tool_call.md) | Emit a structured call with an opaque name | Direct | The route emitted one structured no-argument call. Check arguments and results before binding handlers. |
| [`tool_schema_visibility`](../tool_schema_visibility.md) | Read a required parameter and enum without calling | Direct | The model copied the key and enum without a call. Compare tool_schema to isolate encoding problems. |
| [`tool_schema`](../tool_schema.md) | Use an opaque argument key and enum value | Direct | The structured call matched this schema. A grammar may have supplied the arguments. Validate locally. |
| [`tool_schema_none`](tool_schema_none.md) | Call with schema-only arguments under reasoning.effort none | Direct | The call matched under effort none. A missing reasoning field cannot prove computation stopped. |
| [`tool_result`](../tool_result.md) | Resume a real call with a synthetic result | Direct | A generated call continued with the exact result. Multiple pending IDs need a separate check. |
| [`assistant_call`](../assistant_call.md) | Read text and arguments from one assistant turn | Direct | Both labels survived replay together. This does not test generation of interleaved output. |
| [`parallel_calls`](../parallel_calls.md) | Request two distinct calls in one response | Direct | Two distinct calls arrived in one reply. This says nothing about safe concurrent execution. |
| [`reversed_results`](../reversed_results.md) | Match reversed replies to their call IDs | Controlled | The answers followed IDs across both result orders. Keep IDs and validate pending calls. |
| [`tool_choice_named`](../tool_choice_named.md) | Force the backup function with tool_choice | Controlled | The backup displaced the preferred tool. Check returned names even when forcing a choice. |
| [`tool_choice_none`](../tool_choice_none.md) | Prevent a requested call with tool_choice | Controlled | The call disappeared and the fallback matched. Inspect call counts if only the fallback text failed. |
| [`deferred_tool`](../deferred_tool.md) | Hide one of two definitions | Indirect | One name disappeared from the inventory. Omission alone cannot prove the schema was hidden. |
| [`additional_tools`](additional_tools.md) | Call a function in a later additional_tools item | Controlled | The first late definition worked alone. Test additional_tools_mixed before combining placements. |
| [`search_visibility`](search_visibility.md) | Read a schema inside tool_search_output | Controlled | The structured search exposed a name after empty and plain controls. A call still needs testing. |
| [`search_call`](search_call.md) | Call a function supplied via tool_search_output | Controlled | A synthetic search result enabled the exact call. This skips generation of the search itself. |
| [`search_initiate`](search_initiate.md) | Request a native client-executed tool search | Controlled | A native search call was emitted. Confirm result handling with search_result. |
| [`search_result`](search_result.md) | Follow a real search through to a function result | Direct | Search, invocation and final result completed. This does not establish when the schema entered the prompt. |
| [`additional_tools_mixed`](additional_tools_mixed.md) | Call a late function alongside an upfront function | Controlled | The late tool worked beside an eager one. The test does not invoke the eager tool too. |
| [`additional_tool_result`](additional_tool_result.md) | Complete a call to a newly added function | Direct | A new function completed a real round trip. It was the first function declared. |
| [`tool_choice_required`](tool_choice_required.md) | Require a call despite a request for text | Controlled | A required call displaced a text answer. Validate arguments independently. |
| [`parallel_tool_calls`](parallel_tool_calls.md) | Limit a parallel request to a single call | Controlled | The setting reduced two calls to one. Still enforce any application limit locally. |

### Client-side tool loading

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`client_visibility`](../client_visibility.md) | Read a client-expanded tool description | Controlled | The expanded description revealed its token. Check client_call for restrictions on callable names. |
| [`client_call`](../client_call.md) | Call a client-expanded tool | Controlled | A result-only definition led to the exact call. Check client_types before passing typed arguments. |
| [`client_result`](../client_result.md) | Complete a real lookup with a client-expanded definition | Direct | A live search, late lookup and final answer worked. Check types before binding a handler. |
| [`client_types`](../client_types.md) | Preserve argument types on a client-expanded call | Controlled | The call preserved integer, boolean and numeric string types. Validate other shapes separately. |
| [`client_visibility_cache`](../client_visibility_cache.md) | Reuse the prefix while reading a client-expanded description | Indirect | The token was readable with reported reuse. A hit does not make the tool callable. |
| [`client_cache`](../client_cache.md) | Reuse the prefix while loading a tool on the client | Indirect | A live search led to the right call with reported reuse. No correct call means no cache verdict. |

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
