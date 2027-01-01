# Inspect a Chat Completions route

For `POST /v1/responses`, use the [Responses catalog](responses/README.md)
and pass `--transport responses` to the same CLI. For `POST /v1/messages`
use the [Messages catalog](messages/README.md) with `--transport messages`.
Each transport has its
own request shapes, output decoder and set of probes.

Use the [probe CLI](../../examples/probe.py) from the `llm-client` package.
Choose [named connections](../CONNECTIONS.md) for the model, engine and gateway
combination you want to inspect. The server may format messages into a prompt
or parse model output into tool calls. Compare direct and gateway results
to see whether the gateway changes what the client observes.

```sh
uv run examples/probe.py --list
uv run examples/probe.py --tune --connection default --markdown survey.md
uv run examples/probe.py --connection default direct --only tool_names deferred_tool search_visibility
uv run examples/probe.py --connection default direct --temperature 0 --repeat 2 --json comparison.json --markdown comparison.md
```

For [copyable production profiles](../PROFILES.md), `--tune` runs focused
checks twice. Add `--list` to preview each probe, its evidence strength and
limits without sending requests.

By default, all probes run on `LLM_CONNECTION` or `default`. A full pass costs
100 requests per route per repeat. Cache probes use longer prompts.
Use `--only` to select probes and `--max-tokens` to change the 2,048-token
output limit. Requests may incur charges. Probes never execute real tools.

See the [Hy4.1-Flash results](results/2026-12-31-hy41-flash.md) for a live
comparison and the [controlled comparison](../RESEARCH.md#behavioral-probe-validation)
for an example with deliberately discarded fields.

For cache tests, use fresh seeds and distinct prefixes for each route.
See the [KV cache measurement method](../RESEARCH.md#kv-cache-measurement-method).

## Reading the results

| Verdict | Evidence |
| --- | --- |
| `supported` | Every required control and target check passed on every repeat. |
| `not_observed` | A completed answer missed the target. This can reflect model behavior, a transformation or an ignored field. |
| `rejected` | The target request returned HTTP 400 or 422. This applies to the tested request shape. |
| `inconclusive` | A prerequisite control failed, the response was incomplete, counters were insufficient or repeats disagreed. |
| `error` | The route could not be assessed because of a connection, HTTP, authentication or decoding error. |
| `skipped` | A prerequisite failed for this repeat. The probe sent no requests. |

Each repeat starts with [text](text.md). A failure stops that repeat on
that route. Other probes run when their prerequisites pass. `--only`
includes the prerequisites. Preview the selection with `--list`.

- `tool_order` requires `tool_names`.
- Expanded, deferred and inline tool cache checks require a hit with
  [unchanged tools](stable_tool_cache.md). Without that control, a miss
  tells us little about whether a new definition changed the prefix.
- Responses [first_tool_cache](responses/first_tool_cache.md) requires
  either `prefix_cache` or `continuation_cache`. Both controls run once
  per repeat. An identical retry alone cannot demonstrate reuse after an edit.

A cache hit suggests a shared prefix. Use the independent visibility and
call probes to check what the model could read or invoke.

Within a probe, the first unsuccessful step ends the attempt. A rejected control
is inconclusive for the target. A transport error stays an error. Exit code 1
indicates an unsuccessful baseline or an error in any attempt. A valid capability
survey may contain rejected or unobserved features and still exit 0.

The CLI prints results as they arrive and compares verdicts when all routes
pass the baseline.
Use `--markdown` for a side-by-side matrix linked to these documents. It includes
verdict totals, differences between routes, the decoded reasoning field names
and measured output and cache counts. For missed steps it shows whether a
control failed, the finish reason and the number of returned calls when available.
The JSON report includes the requested model, connection names, UTC start,
seed, generation settings, per-attempt verdict and evidence for every step.
It excludes URLs, API keys, prompts, response bodies, generated arguments and
reasoning text. Only a recognized reasoning field name is recorded.
Each finding records `strength` and `limit`. Each route includes proposed
profile arguments and notes. A failed baseline leaves `profile` null.

### What constitutes evidence

Each fresh run derives opaque markers from its seed, probe name, trial and field.
The three tool schema probes share markers to hold the declaration constant.
The two reasoning field names use identical codes within each replay scenario.
Both preservation switches use the same history as the default text replay.
All routes receive the same markers except in cache tests. Those include the
connection name in the marker derivation to avoid warming the next route on a
shared server. In Python set `cache_namespace` to a distinct value per route.
Use `--seed` to replay a run or
`--repeat` to try different markers. Matching is deterministic, even when sampling
varies. Use a new seed for each cache comparison. A previously cached request
can make the first observation inconclusive.

For visibility tests the expected value appears only in the field being tested.
Exact answers ignore surrounding whitespace and disallow extra tool calls.
For context labels and Responses description-cost controls, a failed
check notes whether all markers appeared in visible text without a call.
This helps distinguish extra wording from a missing label. The note
never changes a verdict or includes the marker.
Structured calls require a `tool_calls` finish, function type, nonblank unique
IDs and the expected decoded argument objects. Prose mentioning a function
cannot satisfy a call check. Controls are separate sessions unless the probe
explicitly tests continuation. Timing, HTTP success and prompt length alone
cannot establish feature support.

A single negative result cannot identify a particular layer as the cause.
Try repeats and inspect the failing step before deciding which features to use.
Review suggested settings before copying them. The CLI leaves application
profiles and ledger compatibility checks in the caller's hands.

## Probe catalog

**How definitive is a pass?** The strength describes the claim being
tested. The verdict tells you what happened on your route.

| Strength | How to use a pass |
| --- | --- |
| Direct | The response itself demonstrates the specific behavior for this input. |
| Controlled | Matched requests isolate a difference. Repeat before choosing a setting. |
| Indirect | Counters or omissions support a hypothesis. Confirm the operation separately. |

A missed answer can reflect generation variability, formatting or a dropped
field. Only a target rejection establishes that this request was refused.
A failed control or conflicting repeats leave the capability unresolved.
See [profile recommendations](../PROFILES.md).

### Messages, output and cache

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`text`](text.md) | Generate an exact visible answer | Direct | One exact reply establishes the baseline. A miss blocks a profile for this route. |
| [`history_user`](history_user.md) | Recall a prior user message | Direct | The earlier user label reached the answer. Longer histories can still be truncated. |
| [`history_assistant`](history_assistant.md) | Recall a prior assistant message | Direct | The prior assistant label was readable. Its role may have been rewritten. |
| [`initial_system`](initial_system.md) | Read the initial system instruction | Direct | The initial label was visible. Test priority separately before relying on it. |
| [`initial_developer`](initial_developer.md) | Read the initial developer instruction | Direct | Developer text reached the answer. The route could have merged it with another role. |
| [`late_system`](late_system.md) | Read the late system instruction | Direct | The late label survived. Its position and authority remain unknown. |
| [`late_developer`](late_developer.md) | Read the late developer instruction | Direct | The late label survived. A user-role conversion could produce the same answer. |
| [`response_schema`](response_schema.md) | Return a schema-only JSON key and value | Direct | Only the schema supplied the key and value. Validate other schemas and outputs locally. |
| [`output_limit`](output_limit.md) | Honor a one-token output limit | Controlled | A full copy became a length stop at one reported token. Check for a minimum if counts exceed one. |
| [`output_budget`](output_budget.md) | Honor a 24-token output limit | Controlled | The route reported exactly 24 tokens at truncation. This does not establish the maximum context. |
| [`stop_sequence`](stop_sequence.md) | Stop before a specified delimiter | Controlled | The copy stopped at the delimiter. This does not identify which layer trimmed it. |
| [`prefix_cache`](prefix_cache.md) | Reuse a long prefix after the suffix changes | Indirect | Reported reads rose after one suffix edit. A miss can depend on cache granularity or eviction. |
| [`identical_cache`](identical_cache.md) | Reuse an identical request | Indirect | An exact retry increased reported reads. A changed request may still miss. |
| [`continuation_cache`](continuation_cache.md) | Reuse the previous turn after generation | Indirect | The next turn recalled the label with reported reuse. Check longer or tool-bearing turns separately. |
| [`stable_tool_cache`](stable_tool_cache.md) | Reuse a fork with the same tools | Indirect | Use the unchanged fork as a control. A miss weakens conclusions about changing tools. |
| [`expanded_tool_cache`](expanded_tool_cache.md) | Reuse a fork after adding an eager tool | Indirect | Both names were visible with reported reuse. Compare the unchanged fork before blaming placement. |
| [`deferred_tool_cache`](deferred_tool_cache.md) | Keep an added tool hidden and reuse the fork | Indirect | Only the eager name appeared with reuse. Check hiding and invocation separately. |

### Reasoning and replay

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`reasoning_default`](reasoning_default.md) | Return reasoning separately by default | Direct | A separate reasoning channel appeared. Its output name alone cannot select an input replay field. |
| [`reasoning_effort`](reasoning_effort.md) | Switch reasoning with high and no_think | Controlled | The requested effort changed visible reasoning. Internal computation and cost remain unknown. |
| [`reasoning_template`](reasoning_template.md) | Switch reasoning with enable_thinking | Controlled | The template flag changed visible reasoning. Other template flags need separate checks. |
| [`replay_text_reasoning`](replay_text_reasoning.md) | Recall reasoning from a text turn | Controlled | Recall from reasoning passed both controls for a plain text turn. Other histories need separate tests. |
| [`replay_text_reasoning_content`](replay_text_reasoning_content.md) | Recall reasoning_content from a text turn | Controlled | Recall from reasoning_content passed both controls for a plain text turn. Other histories need separate tests. |
| [`replay_declared_reasoning`](replay_declared_reasoning.md) | Recall reasoning with an unused tool declared | Controlled | Recall from reasoning passed both controls for a turn with an unused tool. Other histories need separate tests. |
| [`replay_declared_reasoning_content`](replay_declared_reasoning_content.md) | Recall reasoning_content with an unused tool declared | Controlled | Recall from reasoning_content passed both controls for a turn with an unused tool. Other histories need separate tests. |
| [`replay_tool_reasoning`](replay_tool_reasoning.md) | Recall reasoning from a tool turn | Controlled | Recall from reasoning passed both controls for a call with its result. Other histories need separate tests. |
| [`replay_tool_reasoning_content`](replay_tool_reasoning_content.md) | Recall reasoning_content from a tool turn | Controlled | Recall from reasoning_content passed both controls for a call with its result. Other histories need separate tests. |
| [`preserve_thinking`](preserve_thinking.md) | Toggle text-turn recall with preserve_thinking | Controlled | This spelling changed recall of reasoning_content on a text turn. Tool turns can differ. |
| [`preserved_thinking`](preserved_thinking.md) | Toggle text-turn recall with preserved_thinking | Controlled | This alternate spelling changed text recall. Do not assume the other spelling is equivalent. |

### Function calls and discovery

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`tool_names`](tool_names.md) | Recover both hidden tool names | Direct | Both opaque names were readable. A miss may be a formatting error. Check structured calls too. |
| [`tool_order`](tool_order.md) | Follow both declaration orders | Controlled | The reported order followed both permutations. This cannot locate definitions in the prompt. |
| [`tool_description`](tool_description.md) | Read a marker only in the description | Direct | Only the description contained the label. A callable name alone would not establish this. |
| [`tool_call`](tool_call.md) | Emit a structured call with an opaque name | Direct | The route emitted one structured no-argument call. Check arguments and results before binding handlers. |
| [`tool_schema_visibility`](tool_schema_visibility.md) | Read a required parameter and enum without calling | Direct | The model copied the key and enum without a call. Compare tool_schema to isolate encoding problems. |
| [`tool_schema`](tool_schema.md) | Use an opaque argument key and enum value | Direct | The structured call matched this schema. A grammar may have supplied the arguments. Validate locally. |
| [`tool_schema_no_think`](tool_schema_no_think.md) | Call with schema-only arguments under no_think | Direct | The call matched without a reasoning field. Compare tool_schema before attributing a difference to effort. |
| [`tool_result`](tool_result.md) | Resume a real call with a synthetic result | Direct | A generated call continued with the exact result. Multiple pending IDs need a separate check. |
| [`assistant_call`](assistant_call.md) | Read text and arguments from one assistant turn | Direct | Both labels survived replay together. This does not test generation of interleaved output. |
| [`parallel_calls`](parallel_calls.md) | Request two distinct calls in one response | Direct | Two distinct calls arrived in one reply. This says nothing about safe concurrent execution. |
| [`reversed_results`](reversed_results.md) | Match reversed replies to their call IDs | Controlled | The answers followed IDs across both result orders. Keep IDs and validate pending calls. |
| [`tool_choice_named`](tool_choice_named.md) | Force the backup function with tool_choice | Controlled | The backup displaced the preferred tool. Check returned names even when forcing a choice. |
| [`tool_choice_none`](tool_choice_none.md) | Prevent a requested call with tool_choice | Controlled | The call disappeared and the fallback matched. Inspect call counts if only the fallback text failed. |
| [`deferred_tool`](deferred_tool.md) | Hide one of two definitions | Indirect | One name disappeared from the inventory. Omission alone cannot prove the schema was hidden. |
| [`inline_tool`](inline_tool.md) | Call a tool inside a late system message | Controlled | The late system declaration produced the expected call. The server may have moved it upfront. |
| [`search_visibility`](search_visibility.md) | Read a schema inside tool_search_output | Controlled | The structured search exposed a name after empty and plain controls. A call still needs testing. |
| [`search_call`](search_call.md) | Call a function supplied via tool_search_output | Controlled | A synthetic search result enabled the exact call. This skips generation of the search itself. |

### Client-side tool loading

| Probe | What a pass demonstrates | Strength | Limit or follow-up |
| --- | --- | --- | --- |
| [`client_visibility`](client_visibility.md) | Read a client-expanded tool description | Controlled | The expanded description revealed its token. Check client_call for restrictions on callable names. |
| [`client_call`](client_call.md) | Call a client-expanded tool | Controlled | A result-only definition led to the exact call. Check client_types before passing typed arguments. |
| [`client_result`](client_result.md) | Complete a real lookup with a client-expanded definition | Direct | A live search, late lookup and final answer worked. Check types before binding a handler. |
| [`client_types`](client_types.md) | Preserve argument types on a client-expanded call | Controlled | The call preserved integer, boolean and numeric string types. Validate other shapes separately. |
| [`client_visibility_cache`](client_visibility_cache.md) | Reuse the prefix while reading a client-expanded description | Indirect | The token was readable with reported reuse. A hit does not make the tool callable. |
| [`client_cache`](client_cache.md) | Reuse the prefix while loading a tool on the client | Indirect | A live search led to the right call with reported reuse. No correct call means no cache verdict. |

## Running probes in Python

[ProbeProfile](../PROVIDERS.md#configurable-probe-profile) supplies the wire
settings for each experiment. The suite uses the standard client, ledger,
block grouping and response decoder. Supply a factory that opens a new client
for the requested profile. The runner closes each client.

```python
from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.evals.chat_completion import select
from llk_stack.llm_client.evals.recommend import recommend, tuning_probes
from llk_stack.llm_client.evals.runner import evaluate
from llk_stack.llm_client.profiles.probe import ProbeProfile


async def survey(url: str, model: str, key: str):
    def open_client(profile: ProbeProfile):
        return ChatCompletion(base_url=url, model=model, api_key=key, profile=profile)

    findings = await evaluate(
        open_client, select(tuning_probes("chat_completion")), seed=42, repeat=2
    )
    return findings, recommend("chat_completion", findings)
```

To add a probe, register a named `Probe` in the relevant group, use
`Trial.ask` for isolated requests or `Trial.check` on a live session,
and add its method and decision document. Define the scope of a pass in
[the catalog](../../src/llk_stack/llm_client/evals/catalog.py) and add
the matching table row in each applicable transport. Add offline cases in
[the synthetic server tests](../../tests/test_evals.py). They run through
the real client with HTTPX's in-memory transport and require no credentials.
