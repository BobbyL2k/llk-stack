# Appendix · Provider research and source excerpts

[Design](DESIGN.md) · [Provider profiles](PROVIDERS.md) · [Tool definitions](TOOL_DEFINITIONS.md) · [Capability matrix](CAPABILITIES.md)

For future research, record findings in this directory and add dated evidence
here. Link each claim to a primary source, identify the model and interface,
and include a short verbatim excerpt with the retrieval date in UTC. Keep
code excerpts separate when they come from different lines. Distinguish
reference rendering, hosted API guarantees, and local observations. Keep
older entries when later versions change behavior.

## Prompt layout and model behavior

### Qwen

**Q1 · [Qwen3.8-Flash-Next template, lines 346–362, 393–395](https://huggingface.co/Qwen/Qwen3.8-Flash-Next/blob/main/chat_template.jinja#L346-L362) · Retrieved 2026-12-31**

Within the first system envelope the tool loop precedes the caller's text.
Separate excerpts, in source order, show the loop, the subsequent test for
the first message, and the later position guard.

```jinja
{%- for tool in tools %}
```

```jinja
{%- if messages[0].role == 'system' %}
```

> System message must be at the beginning.

**Q2 · [Qwen4-35B-A3B Python encoder, revision c93e56b](https://huggingface.co/Qwen/Qwen4-35B-A3B/blob/c93e56b88723044caa5fb44d752795e41f7a0cc8/encoding_qwen4.py#L492-L514) · Retrieved 2026-12-31**

In this revision all supported effort values, including off, have an
instruction (lines 342–359). The encoder normalizes developer turns to
system turns (441–443), then prepends an effort turn. Only position zero
receives the tool array. Separate excerpts from the encoder follow.

```text
msgs.insert(0, {"role": "system", "content": effort_instructions})
```

```text
tools_norm if i == tools_target else None,
```

Inside [the system renderer](https://huggingface.co/Qwen/Qwen4-35B-A3B/blob/c93e56b88723044caa5fb44d752795e41f7a0cc8/encoding_qwen4.py#L588-L599)
the text goes first, followed by the tool section. The caller's own system
turn comes later. The encoder iterates normalized tools in list order
(lines 859–870, 891–904).

```text
segs.extend(content_segs)
```

```text
self._render_tools_block(segs, tools_norm)
```

**Q3 · [Qwen3.8-Flash-Next model card, thinking controls](https://huggingface.co/Qwen/Qwen3.8-Flash-Next) · Retrieved 2026-12-31**

The example enables thinking and history preservation by default and reads
either reasoning field. Its effort choices differ from Qwen4.

> supported levels are xhigh, medium, and low

```text
"preserve_thinking": True, # on by default
```

### Tencent Hy4.1-flash

**H1 · [Tencent model card, usage and deployment](https://huggingface.co/tencent/Hy4.1-flash) · Retrieved 2026-12-31**

The published Flash and Flash-INT4 examples use the same two effort settings.
Tencent documents OpenAI-compatible serving and the hy_v4 parser for vLLM.

> `reasoning_effort` supports `"high"` (default, thinking enabled) and `"no_think"` (direct responses).

**H2 · [Tencent chat template, revision e083551](https://huggingface.co/tencent/Hy4.1-flash/blob/e08355106a4203e212bc512c809912a28d2509ff/chat_template.jinja) · Retrieved 2026-12-31**

Separate source excerpts below come from the same revision.

- [Lines 30–36 and 255–270](https://huggingface.co/tencent/Hy4.1-flash/blob/e08355106a4203e212bc512c809912a28d2509ff/chat_template.jinja#L255-L270).
  The leading system turn renders tools, caller content, then reasoning mode.
  Later system text is accepted. The template creates a leading turn if needed.
  The option is spelled `preserved_thinking`. It defaults to the presence of
  tools. Lines 278–287 prefer reasoning over reasoning_content when both exist.

```text
{{- render_tools_prompt() -}}
```

- [Lines 61–72 and 116–129](https://huggingface.co/tencent/Hy4.1-flash/blob/e08355106a4203e212bc512c809912a28d2509ff/chat_template.jinja#L116-L129).
  The template unwraps each function before testing its flag. It omits
  deferred schemas and removes both control keys from rendered definitions.
  This does not establish whether the server enforces strict arguments.

```text
if t.defer_loading is not defined or not t.defer_loading
```

```text
if k != 'defer_loading' and k != 'strict'
```

- [Lines 142–178](https://huggingface.co/tencent/Hy4.1-flash/blob/e08355106a4203e212bc512c809912a28d2509ff/chat_template.jinja#L142-L178).
  Consecutive search result parts share one schema section. The renderer
  reads their tool arrays directly, without consulting the initial registry.

```text
item.type == 'tool_search_output'
```

**H3 · Local template render · Tested 2026-12-31**

Rendered H2 in sandboxed Jinja with a JSON filter. The input contained
two eager functions in reverse alphabetical order, one deferred function,
two search calls, reversed tool replies with previously absent schemas, and
a later system message. The test printed these markers in rendered order.

```text
ToolZ -> ToolA -> SysA -> reasoning_effort:high -> QuestionA -> FirstSchema -> SecondSchema -> SysB
Incomplete IDs -> input order
```

The deferred function and control keys were absent. With complete matching
IDs the renderer reordered results into call order. Removing one result ID
preserved submission order for the entire group, matching
[lines 202–228](https://huggingface.co/tencent/Hy4.1-flash/blob/e08355106a4203e212bc512c809912a28d2509ff/chat_template.jinja#L202-L228).
This verifies rendering only. No inference server, model, or KV cache was tested.

### DeepSeek

**D1 · [DeepSeek V4.1 Flash 1214 encoder, render_message](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214/blob/main/encoding/encoding.py) · Retrieved 2026-12-31**

A system message can supply tools at the beginning or later. Its text
precedes its schemas. The two statements are separated by a tools check.

```text
prompt += _format_prompt(system_msg_template, content=content or "")
```

```text
prompt += "\n\n" + render_tools(tools)
```

**D2 · [DeepSeek API, deferred tool loading](https://api-docs.deepseek.com/guides/tool_calls/) · Retrieved 2026-12-31**

The support table distinguishes deepseek-flash from deepseek-v4-pro.
Responses can introduce definitions through client search. The
Anthropic-compatible interface can activate predeclared tools by reference.

> The tools in `tool_search_output.tools` are available from that point in the input.

> The Chat Completion API has no deferred loading.

**D3 · [DeepSeek Chat Completions, function fields](https://api-docs.deepseek.com/api/create-chat-completion/) · Retrieved 2026-12-31**

The function object includes name, description, parameters and optional
strict mode, which the reference marks beta.

> Omitting `parameters` defines a function with an empty parameter list.

### Kimi

**K1 · [Kimi K2.6 template, lines 347–356](https://huggingface.co/moonshotai/Kimi-K2.6/blob/main/chat_template.jinja#L347-L356) · Retrieved 2026-12-31**

The JSON path emits the tool declaration before the history loop. The
template can alternatively accept a preformatted string.

```jinja
<|im_system|>tool_declare<|im_middle|>{{ tools | tojson(separators=(',', ':')) }}<|im_end|>
```

```jinja
{%- for message in hist_msgs -%}
```

**K2 · [Kimi API, dynamic tool loading](https://platform.kimi.com/docs/guide/use-dynamic-tool-loading) · Retrieved 2026-12-31**

The guide distinguishes K3 and later from K2. It requires a complete
definition in a system message without content. Original Chinese excerpts
follow. The tool becomes visible at the insertion point.

> 工具就从哪个位置开始对模型可见

> K3 及后续模型均支持该能力

**K3 · [Kimi API, function definitions](https://platform.moonshot.ai/docs/guide/use-kimi-api-to-complete-tool-calls) · Retrieved 2026-12-31**

The example nests name, description, and parameters inside a function object.

> Declare accepted parameters with JSON Schema

**K4 · [Kimi Code, loading MCP tools on demand](https://github.com/MoonshotAI/kimi-code/blob/main/docs/en/customization/mcp.md#loading-tools-on-demand) · Retrieved 2026-12-31**

This describes the harness on compatible models. It does not establish
support for every model or API.

> the model sees tool names first and loads full schemas through the built-in `select_tools` tool only when needed.

## OpenAI

**O1 · [Responses tool search, adding tools at a specific point](https://developers.openai.com/api/docs/guides/tools-tool-search) · Retrieved 2026-12-31**

The application can insert a developer item directly, independently of
search. Preserve that item during manual replay.

> Tools in an `additional_tools` item become available only after that item appears in the input.

**O1a · [Client-executed search](https://developers.openai.com/api/docs/guides/tools-tool-search) · Retrieved 2026-12-31**

> `tool_search_output.tools` lists the tools a search loaded.

The client can supply previously undeclared functions. Compare D2 and H2
for dedicated output items versus nested result parts.

**O2 · [Prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching) · Retrieved 2026-12-31**

The hosted service describes prefix stability without prescribing an exact
position relative to caller instructions.

> Keep tools consistent. Preserve tool definitions, ordering, and schemas.

**O3 · [Harmony format, function tool example](https://github.com/openai/harmony/blob/main/docs/format.md) · Retrieved 2026-12-31**

The open format's example puts custom functions after instructions inside
the developer turn. It does not establish the hosted Responses layout.

```text
Use a friendly tone.
# Tools
```

**O4 · [Function calling, function definition fields](https://developers.openai.com/api/docs/guides/function-calling) · Retrieved 2026-12-31**

Responses exposes type, name, description, parameters and strictness.
The strict flag applies to arguments.

> Whether to enforce strict mode for the function call

**O5 · [Migrating to Responses](https://developers.openai.com/api/docs/guides/migrate-to-responses) · Retrieved 2026-12-31**

The item model motivated the ledger's ordered output blocks.

> Items are distinct from one another and better represent the basic unit of model context.

**O6 · [Python response type, output_text](https://github.com/openai/openai-python/blob/main/src/openai/types/responses/response.py) · Retrieved 2026-12-31**

The SDK distinguishes display text from the full result.

> Convenience property that aggregates all `output_text` items from the `output` list.

**O7 · [Conversation state](https://developers.openai.com/api/docs/guides/conversation-state) · Retrieved 2026-12-31**

The optional ID mode keeps a continuation identifier in native state.
The [control](evals/responses/previous_response_id.md) tests the follow-up
without replaying earlier input.

> Another way to manage conversation state is to share context across generated responses with the `previous_response_id` parameter.

**O8 · [Reasoning items](https://developers.openai.com/api/docs/guides/reasoning) · Retrieved 2026-12-31**

> Reasoning items in the `output` array will include an `encrypted_content` property

The [Responses profile](PROVIDERS.md#what-survives-export) keeps opaque
reasoning distinct from plain thinking text. Encryption support in the
client was tested with synthetic items. This establishes no claim about
encrypted reasoning on Basalt.

**O9 · [Function calling](https://developers.openai.com/api/docs/guides/function-calling) · Retrieved 2026-12-31**

```text
"type": "function_call_output",
"call_id": item.call_id,
```

The call ID connects the result to the request. A function item also has
its own identity. The transport retains that identity in live session state.

**O10 · [Structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs) · Retrieved 2026-12-31**

> Set `text.format.type` to `"json_schema"`.

The [schema probe](evals/responses/response_schema.md) puts both unknown
values in this field's schema and scores the entire visible object.

**O11 · [Client search and added tools](https://developers.openai.com/api/docs/guides/tools-tool-search) · Retrieved 2026-12-31**

Separate excerpts from the search and direct-insertion examples follow.

```text
"type": "tool_search_call",
"execution": "client",
```

```text
"type": "additional_tools",
"role": "developer",
```

The tests exercise these distinct paths. See O1, O1a and the
[measured results](#hy41-flash-responses-probes) for differences between
a reference interface and a deployed route.

## Open Responses

**R1 · [API reference](https://www.openresponses.org/reference) · Retrieved 2026-12-31**

> POST`/v1/responses`

**R2 · [Item lifecycle](https://www.openresponses.org/specification) · Retrieved 2026-12-31**

> In Open Responses, all items have a lifecycle.

The [transport](../src/llk_stack/llm_client/backends/responses.py) checks
response and item completion before exposing calls to application handlers.
The [offline tests](../tests/test_responses.py) cover incomplete calls,
mixed output order, rejected replies and forked response IDs.

## Google

**G1 · [Gemini GenerateContent request body](https://aistudio.google.com/api-reference/generate-content/generate-content#request-body) · Retrieved 2026-12-31**

The reference lists contents, systemInstruction, and tools as separate
request fields. Their JSON field order does not specify token order.

> A list of `Tools` the `Model` may use to generate the next response.

**G2 · [Gemini FunctionDeclaration](https://ai.google.dev/api/caching) · Retrieved 2026-12-31**

The response and responseJsonSchema alternatives describe tool output.
The latter's documentation says the following.

> Optional. Describes the output from this function in JSON Schema format.

**G3 · [Google Gen AI Python SDK, contents and types](https://googleapis.github.io/python-genai/) · Retrieved 2026-12-31**

The Python SDK accepts dictionaries or Pydantic types and can group
adjacent parts. Separate excerpts follow.

> it groups consecutive non function call parts into a single types.UserContent

> All API methods support Pydantic types for parameters as well as dictionaries.

## Local observations

The deployment operator supplied the versions for the local tests below.
The gateway was **Bifrost v1.6.6**. Qwen3.8-Flash-Next (QFN) ran on
**Basalt v0.8.0** during the earlier tests. Hy4.1-Flash ran on
**Basalt v0.12.0** for both the gateway and direct tests.

Recorded 2026-12-31 from earlier tests of the configured Qwen3.8 gateway.
These are session observations, separate from the published contracts.
The two synthetic instruction probes returned the following test output.

```text
system stop codeword present: True
developer stop codeword present: True
```

Both instructions reached the model in some form. The probes established
neither the role's authority nor the server's insertion point. A separate
synthetic reasoning probe reported 58 prompt tokens without prior reasoning
and 139 with either supported field individually. These tests do not establish
where the gateway inserts tools. No Qwen4 endpoint was tested.


## Local type checking

**T1 · [Block extension tests](../tests/test_extensions.py) · Tested 2026-12-31**

With ty 1.5.0, a synthetic profile accepts its own extra block alongside
core blocks. Removing the expected-error comments produced these excerpts
from the diagnostics for incompatible append and replay calls.

```text
Expected `Block`, found `ExampleHint`
Expected `Ledger[Never]`, found `Ledger[ExampleHint]`
```

Run `ty check --error unused-ignore-comment` to catch a negative test that
stops producing its expected diagnostic. This experiment used an in-memory
mock transport and no model-specific SDK.

### Local Qwen manual tool call

**T2 · [Inventory example](../examples/tool_calling.py) · Tested 2026-12-31**

Basalt v0.8.0 served Qwen3.8-Flash-Next through Bifrost v1.6.6. The model
returned a function call with a string of JSON arguments and no visible content field. The following excerpt
shows the finish reason and message keys recorded by the probe.

```text
tool_calls ['role', 'reasoning', 'reasoning_details', 'tool_calls']
```

The example supplied the matching result ID and resumed generation.
Observed output from the first run with synthetic inventory follows.

```text
stock('A-100') returned 12
12 units
```

### Hy4.1-Flash local feature tests

**H4 · Local `GET /v1/models` and `POST /v1/chat/completions` · Tested 2026-12-31**

The Hy4.1-Flash probes used Bifrost v1.6.6 and Basalt v0.12.0 with
temperature zero, synthetic data and non-streaming requests.
Quoted response values below are verbatim. Token counts are server-reported.

| Probe | Observed output |
| --- | --- |
| 17 × 23, default and `high` | Both returned `391` with separate `reasoning`, 58 completion tokens each. |
| Same prompt, `no_think` | `391`, 2 completion tokens, no reasoning field. |
| Later system instruction requesting a prefix and uppercase | `BLUE: ORCHID` |
| Stock and price in one generation | `tool_calls`, distinct IDs, both entries had `index: 0`. Reasoning present, content absent. |
| Replayed assistant turn, price before stock, matched by ID | `Yes — **2 units are available** (12 in stock).` and `**Total USD price for 2 units:** $10.00 (2 × $5.00/unit).` |

**H5 · Synthetic reasoning replay · Tested 2026-12-31**

Inserted a synthetic warehouse code solely into the previous assistant
tool-call message, followed by a tool result containing only the quantity
and instructions. With `high`, both `reasoning` and `reasoning_content`
tested separately yielded 258 prompt tokens and the following answer.

```text
Warehouse code: BIRCH-749
Quantity: 17
```

Omitting the field yielded 242 prompt tokens and `Warehouse code: UNKNOWN`.
With `no_think` all three variants reported `UNKNOWN`. This checks visibility
during a tool loop. A separate text-only replay with tools defined gave
`UNKNOWN` for `reasoning` and hit the 400-token limit with visible role
markup for `reasoning_content`. Do not assume reliable recall across arbitrary
turns or infer KV cache reuse from these tests.

**H6 · Tool discovery controls · Tested 2026-12-31**

Compared tool results after a synthetic `search_tools` call. The new
function was absent from initial tools. The follow-up requested the exact
discovered name with `no_think`. All requests returned HTTP 200.

| Tool result content | Prompt tokens | Verbatim answer |
| --- | ---: | --- |
| Empty string | 251 | `EMPTY` |
| Array containing a `tool_search_output` part with a wrapped function in `tools` | 251 | `EMPTY` |
| Same function array serialized as text | 319 | `shelf_nimbus_742` |

**H7 · Live search loop and deferred declaration · Tested 2026-12-31**

In a separate live search loop the model repeatedly called `search_tools`
after the structured result. Its second response included the following.

> The first query returned no results. Let me try a few alternative searches.

Text made the name readable, but a request to invoke the new function
produced another search. With the function declared upfront, toggling
`function.defer_loading` between true and false produced 261 prompt tokens
and the same tool list in each case.

```text
search_tools
shelf_nimbus_742
```

### Direct Basalt tests

**H8 · Basalt `GET /v1/models` and `POST /v1/chat/completions` · Tested 2026-12-31**

Basalt v0.12.0 listed `Hy4.1-Flash`. Repeated H4–H7 directly at temperature zero
without streaming, then repeated the H7 controls through the gateway.
Backticks below quote response values. Token counts come from usage fields.

Direct generation returned `391` for all three modes. Default and `high`
returned `reasoning_content` and 58 completion tokens. The gateway exposed
`reasoning` and `reasoning_details`. Direct `no_think` used two completion
tokens and omitted reasoning. The later system instruction produced
`BLUE: ORCHID`. Parallel stock and price calls had distinct IDs, null
content and no index field. Returning results in reverse order reproduced
the H4 answer including `$10.00`.

**H9 · Reasoning replay on direct Basalt · Tested 2026-12-31**

With H6's search tool and `high`, either prior reasoning field increased
the prompt from 242 to 258 tokens. Both runs requested another search for
`warehouse code`. With `no_think`, all three inputs used 245 prompt tokens
and returned `UNKNOWN` for the code.

To separate recall from search behavior, repeated with a stock lookup,
one synthetic tool result and a request to report the code and quantity.
Only the prior assistant reasoning carried the synthetic code.

| Prior field under `high` | Prompt tokens | Verbatim answer |
| --- | ---: | --- |
| `reasoning` | 273 | `BIRCH-749 17` |
| `reasoning_content` | 273 | `BIRCH-749 17` |
| Neither | 257 | `UNKNOWN 17` |

**H10 · Tool visibility and discovery · Tested 2026-12-31**

Repeated the H7 visibility prompt with `search_tools` and a second
function. Each number is a prompt token count.

| Second function | Direct Basalt | Gateway |
| --- | ---: | ---: |
| Omitted | 204 | Untested |
| `function.defer_loading: true` | 204 | 261 |
| `function.defer_loading: false` | 261 | 261 |

Direct omission and deferral both yielded a `search_tools` call with
arguments `{"query": "*"}`. Both gateway settings and direct eager loading
yielded the two names quoted in H7. The gateway path loses the effect of
deferral. This comparison does not identify the exact transformation.

Direct discovery controls returned HTTP 200 throughout.

| Tool result | Prompt tokens | Verbatim answer |
| --- | ---: | --- |
| Empty string | 251 | `EMPTY` |
| `tool_search_output` with bare or wrapped function | 251 | `EMPTY` |
| Same wrapped function with a deferred declaration upfront | 251 | `EMPTY` |
| Text part saying a match was found | 256 | `search_tools` |
| Same text part plus structured search output | 256 | `search_tools` |
| JSON schema array as string or text part | 319 | `shelf_nimbus_742` |

The live search loop repeated the H7 message about no results. Sending the
schema as text made the name readable, but the invocation probe called
`search_tools` again. Structured discovery therefore fails even without the
gateway. These probes cannot distinguish request parsing from template
rendering inside Basalt.

### Behavioral probe validation

**E1 · [Evaluation CLI](../examples/probe.py) and [synthetic responder](../tests/test_evals.py) · Tested 2026-12-31**

This experiment checks the original 35-probe [suite](evals/README.md). A loopback
HTTP server used the test responder on two routes. Both received paired
Chat Completions requests through the real client, with seed 80121,
temperature zero and two trials per probe. The responder read the request
fields without access to the seed or the evaluator's expected values.

One route forwarded all fields. The second removed `response_format`,
`stop`, `tool_choice`, `reasoning_content` and `function.defer_loading`,
and replaced structured search content with an empty string. Both routes
returned HTTP 200. The CLI correctly distinguished the 11 affected probes
from the other 24. The clean route used 130 requests. The filtered route
used 126 because both preservation switches failed on their enabled step
in each repeat.

Verbatim excerpts from the comparison follow.

```text
response_schema                  clean=supported  filtered=not_observed
replay_tool_reasoning_content    clean=supported  filtered=not_observed
deferred_tool                    clean=supported  filtered=not_observed
search_visibility                clean=supported  filtered=not_observed
```

These values describe the synthetic routes only. The deployment observations
for Hy4.1-Flash are recorded separately in [H4–H7](#hy41-flash-local-feature-tests)
and [H8–H10](#direct-basalt-tests).

### Hy4.1-Flash behavioral probes

**H11 · [Output limits](evals/output_limit.md) · Tested 2026-12-31**

The first client-based pass used seed 81230 and temperature zero. The
gateway missed the one-token check. To separate a minimum budget from
ignored limits, both routes received the same color-copying task under
`reasoning_effort=no_think`. The full answer used 31 completion tokens.
The table records returned `usage.completion_tokens` values.

| Requested `max_tokens` | 1 | 3 | 8 | 15 | 16 | 17 | 24 | 32 | 128 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Via Bifrost | 16 | 16 | 16 | 16 | 16 | 17 | 24 | 31 | 31 |
| Direct Basalt | 1 | 3 | 8 | 15 | 16 | 17 | 24 | 31 | 31 |

Both routes reported `length` until 32 and `stop` at 32 and 128. With a
budget of one, the direct answer was `IND`. The gateway returned the
following exact prefix even at a budget of 15.

```text
INDIGO MINT AMBER COBALT MAGENTA PINK BROWN
```

With default reasoning, requests of 1 and 3 again consumed 16 tokens via
Bifrost and the requested count directly. This is consistent with a floor
of 16 on this gateway path. The [24-token probe](evals/output_budget.md)
tests ordinary truncation independently.

**H12 · [Cache controls](evals/prefix_cache.md) · Tested 2026-12-31**

An initial comparison used the same two prompts on both routes. The
second route began with 1,454 of 1,455 tokens already cached and then
reported 1,459 of 1,460. The apparent increase tracked the change in
length. The revised controls use distinct labels per connection, require
a cold start, and compare the increase to half the original prompt size.

With fresh labels, `no_think`, and a common 1,400-word filler, both
routes gave these exact cached-token counts for the same final request
with different trailing letters. All answers returned the reference label.

| Request suffix | A | B | B again | A again | C |
| --- | --- | --- | --- | --- | --- |
| Cached tokens out of 1,460 | 0 | 0 | 1,459 | 1,459 | 0 |

A differently phrased question between the second B and repeated A
also gave zero cached tokens. In a separate [continuation](evals/continuation_cache.md),
both routes answered `READY` and then recovered the label after a new user
message. Under default reasoning, the first request reported 0 of 1,450
tokens cached and the follow-up reported 1,449 of 1,474 on each route.
These are reported counters, with no inference about the cache implementation.

**H13 · [Declaration order](evals/tool_order.md) · Tested 2026-12-31**

In a controlled follow-up both routes saw these two declaration sequences
with identical user messages, first under default reasoning and then with
`no_think`. The model's comma-separated answers were identical in both
orders. Verbatim inventory output follows.

```text
z_38f7bfa13a,a_8f44410888
```

The reversed request put `a_8f44410888` first. It reported 247 of 248
cached tokens under default reasoning and 250 of 251 with `no_think`.
A second experiment with three names also produced a fixed inventory
under permutation. Replacing one name changed the inventory. This supports
name visibility but does not establish that caller order is observable.

**H14 · [Reasoning replay controls](evals/replay_declared_reasoning_content.md) · Tested 2026-12-31**

Direct Basalt answered `UNKNOWN` to the original visible-code control. The
first user turn asked the assistant to remember a code without providing
one. Asking it to assign the code instead yielded `7304DEA116` when that
value was visible in the prior answer. The absent and reasoning-only
variants each returned `UNKNOWN` with no tools declared.

With one unused stock function declared, a second experiment varied the
prior assistant fields. The table quotes exact answers from a matched
request on each route. The neutral reasoning field contained no code.

| Code location | Prior `reasoning_content` | Via Bifrost | Direct Basalt |
| --- | --- | --- | --- |
| Visible assistant text | Absent | `UNKNOWN` | One `tool_calls` response |
| Visible assistant text | Neutral | `5450BD6D81` | `5450BD6D81` |
| Reasoning only | Contains code | `CBCFA0E737` | `CBCFA0E737` |
| Absent | Neutral | `UNKNOWN` | `UNKNOWN` |

The tool-enabled probes now keep the same field layout across controls
and targets. Each target uses a new synthetic code. This distinguishes
ordinary recall problems from loss of a reasoning field. H5 and H9
used different prompts and effort settings.

**H15 · [Schema use](evals/tool_schema.md) and [no_think](evals/tool_schema_no_think.md) · Tested 2026-12-31**

Both routes made an exact parcel lookup call with seed 81230. With seed
504619 and two trials, the default calls instead placed the opaque name,
required key and sole allowed value in visible text. The request supplied
those strings only in the function declaration. Sending the same requests
with `reasoning_effort=no_think` yielded exact structured calls on both
routes. The table quotes the returned finish reasons and token counts
from that controlled comparison at temperature zero.

| Route and effort | Finish reason in both trials | Completion tokens | Exact calls |
| --- | --- | --- | --- |
| Bifrost, default | `stop` | 1567, 916 | 0/2 |
| Direct, default | `stop` | 1571, 997 | 0/2 |
| Bifrost, `no_think` | `tool_calls` | 31, 29 | 2/2 |
| Direct, `no_think` | `tool_calls` | 31, 29 | 2/2 |

The [schema visibility probe](evals/tool_schema_visibility.md) asks for the
parameter and value in a separate session. Seeing those values establishes
access to the definition. Only an actual structured call can be dispatched.
This comparison cannot isolate generation behavior from response parsing.

**H16 · [Tool changes across a fork](evals/stable_tool_cache.md) · Tested 2026-12-31**

The parent session declared a stock function, supplied a label and 1,400
filler words, then generated `READY`. Three forks asked for the label and
all available function names. The controls checked each opaque name in
the visible response. These are the reported `cached_tokens/prompt_tokens`
values from the first experiment.

| Fork | Bifrost | Direct Basalt |
| --- | --- | --- |
| Parent | 0/1607 | 0/1605 |
| Unchanged tools | 2184/2216 | 1636/1673 |
| Added visible definition | 0/2256 | 0/1713 |
| Added deferred definition | 0/2256 | 1672/1673 |

Both routes returned the added visible name. Bifrost also returned the
deferred name. Direct Basalt omitted it. The last direct request could
have reused the unchanged sibling's prompt. The final probes therefore
use separate cold parents for [unchanged](evals/stable_tool_cache.md),
[expanded](evals/expanded_tool_cache.md) and
[deferred](evals/deferred_tool_cache.md) branches. With seed 504619 the
two trials reported these exact follow-up counts.

| Fork | Bifrost | Direct Basalt |
| --- | --- | --- |
| Unchanged | 1938/1970, 1642/1679 | 1814/1849, 2195/2229 |
| Expanded | 0/1829, 0/1725 | 0/1773, 0/1796 |
| Deferred | 0/1720, 0/1848 | 1638/1675, 1641/1678 |

All 12 parents reported zero cached tokens. The direct deferred branch
passed both visibility and reuse checks. That combination alone cannot
distinguish a hidden declaration from a discarded one. H10 addresses
whether a subsequent search result can supply a callable definition.

**H17 · [Live client comparison](evals/results/2026-12-31-hy41-flash.md) · Tested 2026-12-31**

The main batch used 40 probes, seed 504619, temperature zero and a
2,048-token limit. Of 146 gateway responses, 17 used over 1,024 completion
tokens. Of 145 direct responses, 13 did. The maxima were 1,579 and 1,548.
The suite now defaults to 2,048 to accommodate these reasoning turns.
Follow-up batches added the isolated fork tests, separated schema
visibility from invocation, and matched the replay controls.

Selected verbatim CLI lines from the main comparison follow.

```text
output_limit                     default=not_observed  direct=supported
reasoning_template               default=not_observed  direct=supported
tool_choice_none                 default=supported  direct=inconclusive
deferred_tool                    default=not_observed  direct=supported
```

Both routes exposed reasoning under `reasoning_effort=high` and omitted it
under `no_think`. With `chat_template_kwargs.enable_thinking=false`, the
gateway still returned `reasoning` and used 57 and 61 completion tokens.
Direct Basalt returned no reasoning field and used two tokens each time.
The [tool choice](evals/tool_choice_none.md) discrepancy was narrower.
All four disabled responses finished with `stop` and zero calls. One direct
answer missed the exact fallback string.

Both routes returned two distinct parallel calls with the expected names
and empty argument objects. Both associated reversed results correctly.
Neither exposed a new name
through `tool_search_output`. In the first trial, direct and gateway
prompt counts for empty, text and structured results were `224`, `315`
and `224` respectively. The follow-up [invocation](evals/search_call.md)
produced one call in every case, but none matched the discovered function
and required argument. The upfront controls all passed.

**H18 · [Repeated schema calls](evals/tool_schema.md) · Tested 2026-12-31**

Two CLI batches used the same user prompt, schema, seed and limits. Here
are the structured call counts per response. Each trial required one
call with the exact generated name, parameter and value.

| Route | Default, first batch | Default, second batch | `no_think`, second batch |
| --- | --- | --- | --- |
| Bifrost | 0, 0 | 1, 6 | 1, 1 |
| Direct Basalt | 0, 4 | 1, 1 | 1, 1 |

Every single call matched its schema. Every multi-call answer failed.
The matrix retains all four default attempts per route. In the separate
read-only test, both routes copied the key and value exactly in both
trials. The focused comparison in H15 also saw all three strings in
plain text without a structured call. It is separate from these CLI
counts. Temperature zero did not make these requests reproducible.

**H19 · [Reasoning field comparison](evals/results/2026-12-31-hy41-flash.md#probe-results) · Tested 2026-12-31**

The final replay pairs supplied the same synthetic codes in `reasoning`
and `reasoning_content` in separate requests. The two preservation switches
used the text pair's history. Neither route recovered a code after a
completed text turn with no tools. Both returned `stop` and 67 prompt
tokens for every text-only target, including both enabled settings.
The enabled step failed before the disabled step ran for either switch.

With a tool declared or called, the code was sometimes recovered. Bifrost
returned the exact code and quantity in both `reasoning_content` tool
trials. The corresponding `reasoning` trials returned `stop` but missed
the exact answer. Direct Basalt passed one tool trial per spelling. Each
of its other two attempts failed the ordinary visible-code control. The
target could not be assessed in those attempts.

Verbatim lines from separate comparison batches follow.

```text
replay_tool_reasoning_content    default=supported  direct=inconclusive
replay_tool_reasoning            default=not_observed  direct=inconclusive
```

Before the controls were matched, `replay_tool_reasoning` passed twice on
both routes. H5 and H9 also saw recall under explicit `high`. These small
samples demonstrate that replay can work. They do not establish that one
input spelling is always retained or discarded. The field name observed
on model output is a separate property.

### Basalt Responses interface

**H20 · Basalt v0.12.0, direct `GET /openapi.json` · Retrieved 2026-12-31**

Read `components.schemas.ResponsesRequest.properties` on the
[direct connection](CONNECTIONS.md). These are separate verbatim excerpts
from the descriptions of `previous_response_id`, `store` and
`reasoning.properties.summary`, respectively.

> refused: the server is stateless, send the whole conversation

> the server keeps nothing: a `store: true` is answered and not retrievable

> the raw thinking whatever the level

Use the [full input replay path](PROVIDERS.md#continuation-and-replay).
Neither a successful create request nor a returned ID establishes that
the server can recover a parent. Treat both reasoning channels as
sensitive. A field called `summary` does not imply redaction.

The published `ResponsesInputItem` alternatives included messages,
reasoning, calls and call outputs. The advertised tool types were
`function` and `custom`. The schema did not enumerate the additional-tool
and client-search items exercised below. The deployed behavior warrants
separate checks for those inputs.

**H21 · [Native client smoke test](../examples/local_responses.py) and HTTP item inspection · Tested 2026-12-31**

The two-turn example printed `READY` then `CEDAR740` through Bifrost
v1.6.6 and direct Basalt. Both returned reasoning followed by a message
containing `output_text`. A separate test disabled reasoning, received a
`function_call` with both `id` and `call_id`, and recovered a code returned
using the latter in a `function_call_output`. Two verbatim lines from
the sanitized direct client trace follow. The boolean records exact
visible-code recall. The following integer counts calls.

```text
decoded tool_calls False 1 Usage(input_tokens=193, output_tokens=9, cached_tokens=0, reasoning_tokens=0)
replay stop True Usage(input_tokens=222, output_tokens=4, cached_tokens=201, reasoning_tokens=0)
```

Both routes returned `input_tokens` and `output_tokens` with nested cached
and reasoning counts. The published `Usage` type also motivated decoding
`prompt_tokens` and `completion_tokens`. A one-token direct response had
status `incomplete` and reason `max_output_tokens`, even though the local
`ResponseObject.status` enum omitted that status.

### Hy4.1-Flash Responses probes

**H22 · [Responses comparison](evals/results/2026-12-31-hy41-flash-responses.md) · Tested 2026-12-31**

The 57 probes used seed 375210, temperature 0, a 2,048-token default
budget and two trials per route. The 47-probe core run began at 13:04 UTC.
Four focused batches starting at 13:09, 13:12, 13:15 and 13:17 UTC added
three content-only variants, two late tool tests, two mixed-placement
checks and three native search tests. Each batch repeated its text
baseline. The report contains 223 and 220 scored request observations
respectively, including controls and excluding duplicate baselines.

The isolated ID test passed full replay before attempting the stored
follow-up. Both routes rejected the ID-only request on both trials. A
one-token limit produced 16 output tokens via the gateway and one on the
direct route. A 24-token limit yielded 24 tokens on both. Verbatim lines
from the CLI follow.

```text
item_replay                      supported       2/2  reasoning.content
previous_response_id             rejected        0/2  recall via previous_response_id (HTTP 400)
```

```text
output_limit                     default=not_observed  direct=supported
replay_declared_content          default=not_observed  direct=supported
tool_schema                      default=not_observed  direct=inconclusive
```

**H23 · [Reasoning channels](evals/responses/reasoning_summary.md) and [matched replay](evals/responses/replay_declared_content.md) · Tested 2026-12-31**

Both routes returned correct products while changing from
`reasoning.content` to `reasoning.summary` when requested. With no
functions, none of the three layouts recovered a synthetic previous code.
With an unused function, direct Basalt recovered content alongside an
empty summary twice. The gateway missed twice. Both recovered a populated
summary twice. In the gateway content trials the target used 217 input
tokens, the same count as the negative control. The corresponding direct
targets used 235 and 234.

A separate field-isolation check compared the same synthetic code under
four layouts. The following are verbatim trace lines for the declared,
unused function. The last three numbers are input, cached and output
tokens. The displayed code is a synthetic test fixture.

```text
default declared standard stop UNKNOWN 217 0 1080
default declared content-only stop A8C5EF9632 235 0 665
default declared summary stop A8C5EF9632 235 234 1545
default declared both stop A8C5EF9632 235 234 1286
direct declared standard stop A8C5EF9632 235 234 952
direct declared content-only stop A8C5EF9632 235 234 1137
direct declared summary stop A8C5EF9632 235 234 892
direct declared both stop A8C5EF9632 235 234 1106
```

In the last layout only the summary contained a different synthetic code.
Both routes returned the content code. In the repeated
[content-only probe](evals/responses/replay_declared_content_only.md),
one gateway target missed and both direct positive controls failed.
Removing an empty summary is therefore an opt-in experiment. Tool-turn
recall was also inconclusive. Keep required application state explicit.

**H24 · [Function schema](evals/tool_schema.md), [choice](evals/tool_choice_none.md) and [late placement](evals/responses/additional_tools_mixed.md) · Tested 2026-12-31**

Both routes read the hidden schema key and value twice. At default effort
the gateway returned all markers as text without a structured call twice.
Direct Basalt did so once. With `reasoning.effort=none` all four calls
matched. With `tool_choice=none` every response had zero calls, but one
per route missed its exact fallback. Required and named choice, parallel
call limiting and reversed results all passed.

An `additional_tools` item carrying the first function worked, including
a three-turn call and result. Adding an unrelated upfront function changed
the result. Both controls passed and neither route emitted the requested
parcel call. Here are verbatim CLI lines from the mixed batch.

```text
first_tool_cache                 not_observed    0/2  expected tool visibility and prefix reuse
additional_tools_mixed           not_observed    0/2  late function alongside upfront function
```

With the first late tool visible, the four follow-ups reported zero
cached tokens. With an upfront stock function already present, the fork
showed high reuse, but failed to return both names. In a separate fork
with stock upfront and price added late, both routes listed only stock,
and both called stock when asked for price. The probes cannot establish
the server's internal rendering order.

**H25 · [Native search](evals/responses/search_result.md) and [search cache](evals/responses/search_cache.md) · Tested 2026-12-31**

The client supplied only a search declaration. Both routes returned a
native `tool_search_call` with the correct opaque goal. The harness used
the actual call ID to supply a `tool_search_output` containing a new
function. The next call matched the hidden name, required key and value.
Returning a fresh code under that second ID yielded the exact final answer.
The earlier [Chat Completions test](#hy41-flash-behavioral-probes) used a
different representation and failed the discovery task.

```text
search_cache                     not_observed    0/2  call the newly discovered function
search_initiate                  supported       2/2  reasoning.content
search_result                    supported       2/2  reasoning.content
```

The long-prefix test also generated the correct discovered call in all
four trials. Its cache requirement failed. The two Bifrost follow-ups
reported 0 of 1,867 and 0 of 1,891 cached tokens. Direct Basalt reported
0 of 1,928 and 0 of 1,956. Stable-tool forks and ordinary continuations
passed the same reuse threshold. See the
[per-trial counters](evals/results/2026-12-31-hy41-flash-responses.md#reported-tokens).
These measurements cover the loading turn only.

**H26 · [Focused client rerun](evals/responses/README.md) · Tested 2026-12-31**

A fresh seed (375251) repeated text, full replay, native search completion
and search caching once per route after the decoder checks were tightened.
Both routes matched the original verdicts. Bifrost reported 0 of 1,880
cached tokens on the loading turn and direct Basalt reported 0 of 1,938.
The extra trials are separate from the 57-probe comparison. Both CLI
sections contained these lines.

```text
item_replay                      supported       1/1  reasoning.content
search_cache                     not_observed    0/1  reuse the prefix when calling the discovered function
search_result                    supported       1/1  reasoning.content
```

### Basalt prompt placement

**B1 · [Basalt v0.12.0](https://github.com/jesdga95/basalt/releases/tag/v0.12.0) · Retrieved 2026-12-31 UTC**

The [tagged source tree](https://github.com/jesdga95/basalt/tree/09a63c28966a905ba28752d74fd99a7ce970c961)
was the reference for these checks. The 40 downloaded documentation and
source files matched their Git blob IDs. The deployment version was
supplied by the operator. The live tests independently checked behavior.

> Basalt 0.12.0

**B2 · [Responses tool results](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/api/responses.py#L307-L321) and [tool registry](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/api/responses.py#L509-L550) · Retrieved 2026-12-31 UTC**

The same native search output takes two paths. First the input converter
keeps the returned schemas as text in the tool result.

```python
content = json.dumps(tools, ensure_ascii=False)
```

The tool collector separately scans history when client search is declared.

> Re-advertise what earlier tool_search_output items in the history found.

It adds previously absent functions to the request-wide template tools.
Existing names are skipped. This explains why the original H25 exchange
could invoke a new function yet lost reuse at discovery. The server's
[regression tests](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/tests/test_tool_search.py#L156-L195)
also scope re-declaration to requests that still offer native search.

```python
def test_historical_search_without_current_declaration_does_not_add_tools(self):
```

[Direct insertion](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/api/responses.py#L385-L415)
is a different path. The server only sources its active set from
`additional_tools` if the request omits the top-level `tools` field.
An explicitly empty array also blocks this fallback, explaining the
distinction between the first and mixed late definitions in H24.

```python
if "tools" not in req:
```

**B3 · [Responses handler](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/handler_chat.py#L211-L223) and [prompt preparation](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/service_prompt.py#L55-L65) · Retrieved 2026-12-31 UTC**

The [handler passes messages and prompt tools separately](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/handler_chat.py#L269-L274).
The request collector runs before the model-specific renderer. H2 places
the Hy4.1 tool list in the initial system envelope. A different model
may render the list differently while receiving the same collected set.

```python
tools, names, skipped = responses_api.request_tools(req)
```

```python
return prompt_tools, offered, force
```

[Tool ordering](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/frontend.py#L594-L623)
can also persist between requests. A remembered order with sufficient
name overlap takes precedence, consistent with the earlier order failures.

> Put `tools` in the order their names were first seen

**B4 · [Search prefix comparison](evals/results/2026-12-31-hy41-flash-placement.md#search-prefix-comparison) · Tested 2026-12-31 UTC**

Hy4.1-Flash on Basalt v0.12.0, directly and through Bifrost v1.6.6.
Both batches used seed 430581, temperature zero, two trials and a
2,048-token limit. The placement cases requested effort `none` to reduce
variation in the acknowledgement and exact label controls. The initial
exploration at default effort had inconsistent acknowledgements. The
reported batches are separate from these exploratory runs.

The [prefix probe](evals/responses/search_hoist_cache.md) used fresh
sessions and five independently marked pairs. Every follow-up issued the
exact structured call. Stable upfront controls hit, changed descriptions
missed, and the only search hits followed the exact upfront prime.
In both trials the gateway reused 1,687 tokens. Direct Basalt reused
1,690 and 1,687. All absent and decoy primes produced zero follow-up
hits. This isolates the declaration from search-result visibility and
from unrelated cache loss.

```text
search_hoist_cache               supported       2/2
search_schema_copies             supported       2/2
```

**B5 · [Description cost](evals/results/2026-12-31-hy41-flash-placement.md#search-description-cost) · Tested 2026-12-31 UTC**

The [second test](evals/responses/search_schema_copies.md) varied only
the length of the description within each case and required exact recall
of an opaque label. Every trial gave the same deltas. These are verbatim
rows from the generated report. Each cell gives cached/input tokens before
and after padding, then the difference in total input tokens.

```text
| 1 | upfront | 0/280 → 0/536 (+256) | 0/280 → 0/536 (+256) |
| 1 | result | 0/286 → 0/542 (+256) | 0/286 → 0/542 (+256) |
| 1 | both | 0/338 → 0/850 (+512) | 0/338 → 0/850 (+512) |
| 1 | search | 337/338 → 849/850 (+512) | 337/338 → 849/850 (+512) |
```

The native request immediately followed the explicit double placement.
It reused all but the last input token with both lengths. Taken with B2
and B4, this supports both upfront re-declaration and result retention.
Only the added description text doubled in this measurement. Fixed
schema overhead depends on each rendering.

**B6 · [Role conversion](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/frontend.py#L566-L571) and [model default](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/models/__init__.py#L50) · Retrieved 2026-12-31 UTC**

[Responses input conversion](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/api/responses.py#L255-L263)
maps developer to system. The frontend then applies a model flag to
late system turns. The default for later text turns is described as follows.

> they become user messages in place

```python
late_system = False
```

The [Muse](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/models/museglimmer.py#L640-L642)
and [Mistral](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/models/mistral5.py#L420)
dialects both override it for ordinary text histories.

```python
late_system = True
```

**B7 · [Late role comparison](evals/results/2026-12-31-hy41-flash-placement.md#late-role-comparison) · Tested 2026-12-31 UTC**

The [role test](evals/responses/late_system_user_cache.md) placed the
long filler inside the message whose role changed. Both routes recovered
the correct labels. All eight role swaps reused every input token except
one, like identical retries. An early label edit yielded zero hits.
Visibility alone never established that the system role survived.

```text
| 1 | user-system | 0/1479 → 1478/1479 | 0/1480 → 1479/1480 |
| 1 | system-user | 0/1481 → 1480/1481 | 0/1482 → 1481/1482 |
```

**B8 · [Messages adapter](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/frontend.py#L816-L862) and [0.11 release notes](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/changelog/0.11.0.md#L99) · Retrieved 2026-12-31 UTC**

The Messages adapter separates known deferred definitions from the eager
list and expands matching references as text inside tool results.

```python
target = deferred if t.get("defer_loading") is True else eager
```

> `/v1/messages` expands `defer_loading` tool references in search results and keeps the prompt prefix

This is a promising comparison on the same model. It requires a
previously registered schema. No Messages request was measured in B4–B7.

### Basalt model selection

**M1 · [Basalt v0.12.0 model matrix](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/index.md) and [pack inventory](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/models.json) · Retrieved 2026-12-31 UTC**

The [download shortlist](BASALT.md) prioritizes distinct tests for the
client. Configuration, engine version and quantization can all affect the
result. These are source-based expectations. The live role and search
measurements above cover Hy4.1-Flash only.

> picks the chat format, tool syntax and thinking switch.

The inventory identifies the selected Muse file as
`Muse-Glimmer-1.5-30B-NVFP4.basalt`.

**M2 · Model behavior · All sources retrieved 2026-12-31 UTC**

The excerpts identify specific reasons to run or defer each experiment.
B6 covers the two late-system overrides. B2–B3 explain why a change of
weights alone is unlikely to change how the Responses route gathers tools.

| Source | Short verbatim excerpt | Probe implication |
| --- | --- | --- |
| [Meta model card](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B) | “a 30-billion-parameter causal language model with a dedicated perception encoder” | The 30B release also offers a path to media blocks. |
| [Muse format](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/museglimmer.md#chat) | “`to=user` the answer, `to=commentary` an update” | Look for intermediate messages and whether the template's date changes the prefix. |
| [Muse parser](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/models/museglimmer.py#L363-L374) | `if recipient == "self" or recipient == "commentary" and self.json_answer:` | A JSON request routes commentary into reasoning. In ordinary output it can join content. The transport cannot assume recipients remain available. |
| [Inkling 2 Mini](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/inkling2.md#chat-thinking-and-tools) | “at `none` the model still writes a short thinking block” | Test JSON function arguments and compare effort 1–100, plain output and constrained output. |
| [Qwen4 renderer](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/qwen4-35b-a3b.md#chat) | “Replies are read by token id” | Compare literal markup with a real structured call. |
| [Qwen4 tokenizer](https://huggingface.co/Qwen/Qwen4-35B-A3B/blob/main/README-tokenizer.md) | “Tool results are sorted by assistant call order only when every message in a consecutive tool-result run is text-only” | Also require explicit matching IDs. Compare B6 with the [reference encoder in Q2](#qwen). |
| [Mistral 5 Nano](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/mistral5.md#chat-format) | “Consecutive user messages are one `[INST]` turn” | Test merging across block boundaries, late instructions and persistent reasoning at `none`. The [pack](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/mistral5.md#pack) is 55.15 GiB. |
| [Gemma 4](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/gemma4.md#chat) | “the parser turns them into JSON” | Check string delimiters, nested arguments and thinking on/off. The 12B text pack is 13.4 GiB. |
| [DeepSeek adapter](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/models/deepseek41.py#L54-L66) | `msgs[0]["tools"] = wrapped` | When there is no initial system message, the adapter inserts one. Contrast with the later system tool support in [D1](#deepseek). |
| [DeepSeek-V4.1-Flash](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/deepseek41.md#tool-calls) | “a DSML call block” | Use this for DSML parser coverage. [Hosted deferred loading](https://api-docs.deepseek.com/guides/tool_calls/) is a separate contract from Basalt. |
| [Qwen3.8-Flash-Next](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/qwen38-flash-next.md#chat-thinking-and-tools) | “the model may write the call before its own `</think>`” | Check whether the server returns a structured call without exposing call markup as answer text. |
| [Qwen3.8-27B](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/qwen38-27b.md) | “A dense model.” | The feature matrix lists similar tools and effort controls to Flash-Next. |
| [Qwen3.6-35B-A3B](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/qwen36-35b-a3b.md) | “Qwen3.6-35B-A3B is deprecated.” | A compatibility run needs a build with this model enabled. |
| [Hy4.1 and Hy4](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/hy41-flash.md#chat) | “The original Hy4-flash template also supports `max`.” | Test if this tier differs from `high` on the older release. |
| [ERNIE-5.5-Flash](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/ernie55.md#pack) | “166.72 GB” | A large text-only download for another XML call syntax. |
| [GLM-5.3-Flash pack](https://github.com/jesdga95/basalt/blob/v0.12.0/docs/models/glm-5-3-flash.md#pack) | “No published pack.” | This release's instructions require conversion. |
| [GLM dialect](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/models/glm5next.py#L303-L309) | “`clear_thinking` is the switch” | Check prior-turn reasoning separately from current generation. |

**M3 · Basalt pack listings · All retrieved 2026-12-31 UTC**

These are single-file download sizes, copied from the file listings.
No weights were downloaded. The memory required to serve each pack
depends on hardware, offloading, context length and concurrency.

| Listing | Verbatim filename | Listed size |
| --- | --- | --- |
| [Muse Glimmer](https://huggingface.co/jesdga/Muse-Glimmer-1.5-Basalt/tree/main) | `Muse-Glimmer-1.5-30B-NVFP4.basalt` | 19.3 GB |
| [Inkling 2 Mini](https://huggingface.co/jesdga/Inkling-2-Mini-Basalt/tree/main) | `Inkling-2-Mini-NVFP4-MX8.basalt` | 19.6 GB |
| [Qwen4](https://huggingface.co/jesdga/Qwen4-35B-A3B-Basalt/tree/main) | `Qwen4-35B-A3B-NVFP4.basalt` | 34.4 GB |
| [DeepSeek](https://huggingface.co/jesdga/DeepSeek-V4.1-Flash-1214-Basalt/tree/main) | `DeepSeek-V4.1-Flash-1214-UD-IQ1_M.basalt` | 260 GB |
