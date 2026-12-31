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

An adapter could keep a continuation identifier in native state.

> Another way to manage conversation state is to share context across generated responses with the `previous_response_id` parameter.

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
