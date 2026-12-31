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

A local Qwen3.8-Flash-Next request returned a function call with a string
of JSON arguments and no visible content field. The following excerpt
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
