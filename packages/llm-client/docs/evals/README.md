# Inspect a Chat Completions route

For `POST /v1/responses`, use the [Responses catalog](responses/README.md)
and pass `--transport responses` to the same CLI. For `POST /v1/messages`
use the [Messages catalog](messages/README.md) with `--transport messages`.
Each transport has its
own request shapes, output decoder and set of probes.

Use the [probe CLI](../../examples/probe.py) from the `llm-client` package.
Choose [named connections](../CONNECTIONS.md) for the model, engine and gateway
combination you want to inspect. The route includes any server-side template,
normalization or parsing. Compare two routes to narrow down where behavior changes.

```sh
uv run examples/probe.py --list
uv run examples/probe.py --env default direct --only tool_names deferred_tool search_visibility
uv run examples/probe.py --env default direct --temperature 0 --repeat 2 --json comparison.json --markdown comparison.md
```

With no arguments the CLI runs all probes on `LLM_ENV` or the default connection.
A full successful pass makes 97 model requests per route per repeat, sequentially.
Use `--only` for a smaller run. The text baseline always runs first. Output is
limited to 2,048 tokens per request unless changed with `--max-tokens`. The eight cache
probes each send two longer prompts. These are real requests and may incur charges.
No function handlers are bound or executed.
See the [Hy4.1-Flash results](results/2026-12-31-hy41-flash.md) for a live
comparison and the [controlled comparison](../RESEARCH.md#behavioral-probe-validation)
for an example with deliberately discarded fields.

For Basalt, disregard cache measurements collected before 2026-12-31
14:10 UTC, including placement inferences based on those measurements.
See the [revalidation record](../RESEARCH.md#kv-cache-revalidation).

## Reading the results

| Verdict | Evidence |
| --- | --- |
| `supported` | Every required control and target check passed on every repeat. |
| `not_observed` | A completed answer missed the target. This can reflect model behavior, a transformation or an ignored field. |
| `rejected` | The target request returned HTTP 400 or 422. This applies to the tested request shape. |
| `inconclusive` | A prerequisite control failed, the response was incomplete, counters were insufficient or repeats disagreed. |
| `error` | The route could not be assessed because of a connection, HTTP, authentication or decoding error. |
| `skipped` | The text baseline failed for this trial. No dependent requests were made. |

The first unsuccessful step ends that attempt. An explicit rejection on a control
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
A probe verdict never rewrites a production profile or marks a ledger compatible.

## Probe catalog

### Messages, output and cache

- [`text`](text.md) — Generate an exact visible answer
- [`history_user`](history_user.md) — Recall a prior user message
- [`history_assistant`](history_assistant.md) — Recall a prior assistant message
- [`initial_system`](initial_system.md) — Read the initial system instruction
- [`initial_developer`](initial_developer.md) — Read the initial developer instruction
- [`late_system`](late_system.md) — Read the late system instruction
- [`late_developer`](late_developer.md) — Read the late developer instruction
- [`response_schema`](response_schema.md) — Return a schema-only JSON key and value
- [`output_limit`](output_limit.md) — Honor a one-token output limit
- [`output_budget`](output_budget.md) — Honor a 24-token output limit
- [`stop_sequence`](stop_sequence.md) — Stop before a specified delimiter
- [`prefix_cache`](prefix_cache.md) — Reuse a long prefix after the suffix changes
- [`identical_cache`](identical_cache.md) — Reuse an identical request
- [`continuation_cache`](continuation_cache.md) — Reuse the previous turn after generation
- [`stable_tool_cache`](stable_tool_cache.md) — Reuse a fork with the same tools
- [`expanded_tool_cache`](expanded_tool_cache.md) — Reuse a fork after adding an eager tool
- [`deferred_tool_cache`](deferred_tool_cache.md) — Keep an added tool hidden and reuse the fork

### Reasoning and replay

- [`reasoning_default`](reasoning_default.md) — Return reasoning separately by default
- [`reasoning_effort`](reasoning_effort.md) — Switch reasoning with high and no_think
- [`reasoning_template`](reasoning_template.md) — Switch reasoning with enable_thinking
- [`replay_text_reasoning`](replay_text_reasoning.md) — Recall reasoning from a text turn
- [`replay_text_reasoning_content`](replay_text_reasoning_content.md) — Recall reasoning_content from a text turn
- [`replay_declared_reasoning`](replay_declared_reasoning.md) — Recall reasoning with an unused tool declared
- [`replay_declared_reasoning_content`](replay_declared_reasoning_content.md) — Recall reasoning_content with an unused tool declared
- [`replay_tool_reasoning`](replay_tool_reasoning.md) — Recall reasoning from a tool turn
- [`replay_tool_reasoning_content`](replay_tool_reasoning_content.md) — Recall reasoning_content from a tool turn
- [`preserve_thinking`](preserve_thinking.md) — Toggle text-turn recall with preserve_thinking
- [`preserved_thinking`](preserved_thinking.md) — Toggle text-turn recall with preserved_thinking

### Function calls and discovery

- [`tool_names`](tool_names.md) — Recover both hidden tool names
- [`tool_order`](tool_order.md) — Follow both declaration orders
- [`tool_description`](tool_description.md) — Read a marker only in the description
- [`tool_call`](tool_call.md) — Emit a structured call with an opaque name
- [`tool_schema_visibility`](tool_schema_visibility.md) — Read a required parameter and enum without calling
- [`tool_schema`](tool_schema.md) — Use an opaque argument key and enum value
- [`tool_schema_no_think`](tool_schema_no_think.md) — Call with schema-only arguments under no_think
- [`tool_result`](tool_result.md) — Resume a real call with a synthetic result
- [`assistant_call`](assistant_call.md) — Read text and arguments from one assistant turn
- [`parallel_calls`](parallel_calls.md) — Request two distinct calls in one response
- [`reversed_results`](reversed_results.md) — Match reversed replies to their call IDs
- [`tool_choice_named`](tool_choice_named.md) — Force the backup function with tool_choice
- [`tool_choice_none`](tool_choice_none.md) — Prevent a requested call with tool_choice
- [`deferred_tool`](deferred_tool.md) — Hide one of two definitions
- [`inline_tool`](inline_tool.md) — Call a tool inside a late system message
- [`search_visibility`](search_visibility.md) — Read a schema inside tool_search_output
- [`search_call`](search_call.md) — Call a function supplied via tool_search_output

## Running probes in Python

[ProbeProfile](../PROVIDERS.md#configurable-probe-profile) supplies the wire
settings for each experiment. The suite uses the standard client, ledger,
block grouping and response decoder. Supply a factory that opens a new client
for the requested profile. The runner closes each client.

```python
from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.evals.chat_completion import select
from llk_stack.llm_client.evals.runner import evaluate
from llk_stack.llm_client.profiles.probe import ProbeProfile


async def survey(url: str, model: str, key: str):
    def open_client(profile: ProbeProfile):
        return ChatCompletion(base_url=url, model=model, api_key=key, profile=profile)

    return await evaluate(
        open_client, select(["tool_schema", "replay_tool_reasoning"]), seed=42
    )
```

To add a probe, register a named `Probe` in the relevant group, use
`Trial.ask` for isolated requests or `Trial.check` on a live session,
and add its document and link here. Add offline cases in
[the synthetic server tests](../../tests/test_evals.py). They run through
the real client with HTTPX's in-memory transport and require no credentials.

## Client-side tool loading

- [`client_visibility`](client_visibility.md) — Read a client-expanded tool description
- [`client_call`](client_call.md) — Call a client-expanded tool
- [`client_types`](client_types.md) — Preserve argument types on a client-expanded call
- [`client_visibility_cache`](client_visibility_cache.md) — Reuse the prefix while reading a client-expanded description
- [`client_cache`](client_cache.md) — Reuse the prefix while loading a tool on the client
