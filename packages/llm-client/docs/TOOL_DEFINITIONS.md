# Tool definitions across providers

[Client design](DESIGN.md) · [Tool calling guide](TOOLS.md) · [Research appendix](RESEARCH.md) · [Capability matrix](CAPABILITIES.md)

**Keep one `ToolDefinition` block per tool, in declaration order.** A backend
can group adjacent definitions into one native item. It must preserve where
each tool first becomes available. These are research findings about custom
functions. The Qwen3.8 profile implements upfront declarations and manual calls.

## Where do initial tool definitions appear?

Here **system text** means the caller's instructions. An encoder can also
generate its own system turn. The arrows show rendered order, omitting
delimiters and tool-use directions. HTTP field order cannot establish it.

| Reference format | Initial order with tools and caller instructions |
| --- | --- |
| [Qwen3.8-Flash-Next](RESEARCH.md#qwen) | Optional effort guidance → tools → caller system text, all inside one system turn. |
| [Qwen4-35B-A3B](RESEARCH.md#qwen) | First system turn contains effort guidance → tools. Then comes the caller's system turn. Developer turns become system turns. |
| [Tencent Hy4.1-flash](RESEARCH.md#tencent-hy41-flash) | Eager tools → caller system text → reasoning mode. Later system turns carry text only. |
| [DeepSeek V4.1 Flash 1214](RESEARCH.md#deepseek) | Within a system turn, caller system text → tools → optional response format. |
| [Kimi K2.6](RESEARCH.md#kimi) | Separate tool declaration → history, including caller system text. K3's hosted guide does not establish the same initial order. |
| [OpenAI Harmony](RESEARCH.md#openai) | System turn → developer turn containing instructions followed by custom functions. Built-ins have separate conventions. |
| [Anthropic Messages](RESEARCH.md#anthropic-messages) | The documented cache hierarchy is tools → top-level system → messages. Custom search can expose a deferred function at a tool result. |
| [OpenAI Responses](RESEARCH.md#openai) and [Gemini GenerateContent](RESEARCH.md#google) | Request-level declarations. Exact placement relative to caller text is unverified. |

**Cache implication.** In both Qwen examples a change to the tool list can
invalidate cached caller instructions that come after it. In the DeepSeek
encoder the preceding text can remain stable. Keep ledger order independent
of rendering order and measure actual reuse on the target endpoint.

## Can the application introduce a tool after the first turn?

Consider a user who authorizes an inventory lookup halfway through a session.

```text
[instructions] [user] [answer] [define stock] [user] [call stock]
                               ↑ first point where stock is available
```

An **inline definition** supplies a new schema at that position. **Deferred
loading** can instead expose an earlier declaration by reference. Replacing
a request-wide tool list on the next call can change the entire prompt prefix
and cannot express the original point of introduction.

| Model and interface | How a tool can become available later |
| --- | --- |
| [OpenAI Responses](https://developers.openai.com/api/docs/guides/tools-tool-search) | **Inline.** Insert an `additional_tools` input item with role `developer` and a `tools` array. Keep it at the same position on replay. Client-executed search can also return new definitions through `tool_search_output`. |
| [Google Gemini GenerateContent](https://ai.google.dev/api/generate-content) | **Request-wide.** The API places `tools` alongside `contents`. No documented declaration inside a conversation turn was found. |
| [Anthropic Messages](RESEARCH.md#anthropic-messages) | **By reference.** Return `tool_reference` parts inside the search call's `tool_result`. Include matching deferred definitions on that request. Supported Claude models also offer beta mid-conversation tool changes. [Basalt](CAPABILITIES.md#messages) was tested with client-side references. |
| [Qwen3.8-Flash-Next template](https://huggingface.co/Qwen/Qwen3.8-Flash-Next/blob/main/chat_template.jinja) | **Upfront.** The template renders the supplied tools in the leading system section. A serving engine could extend this format. |
| [Qwen3.8-Flash-Next via Basalt Messages](RESEARCH.md#qwen-on-basalt-messages) | **Deferred by the engine.** Basalt passes only eager tools to the template and writes each referenced schema as JSON in a normal tool result. Keep the deferred schema in subsequent requests for replay. |
| [Qwen4-35B-A3B encoder](https://huggingface.co/Qwen/Qwen4-35B-A3B/blob/c93e56b88723044caa5fb44d752795e41f7a0cc8/encoding_qwen4.py#L492-L514) | **Upfront.** Only turn zero receives the tool list. Later system and developer text can be rendered, but the encoder does not load new schemas from those turns. |
| [Tencent Hy4.1-flash template](RESEARCH.md#tencent-hy41-flash) | **Deferred and search-based.** A function marked `defer_loading` stays out of the initial prompt. A tool reply can carry full schemas as `tool_search_output` parts, even for tools absent from the original list. |
| [DeepSeek V4.1 reference encoder](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214/blob/main/encoding/encoding.py) | **Inline.** A later system message can carry its own `tools`. This requires access to that encoder or a server exposing the same format. |
| [DeepSeek hosted APIs](https://api-docs.deepseek.com/guides/tool_calls/) | **Endpoint-dependent.** For `deepseek-flash`, Responses accepts full definitions in a matching client `tool_search_output`. The Anthropic-compatible endpoint loads previously declared tools by reference, including via `tool_addition`. Chat Completions is request-wide. The guide excludes `deepseek-v4-pro` from deferred loading. |
| [Kimi K3 and later](https://platform.kimi.com/docs/guide/use-dynamic-tool-loading) | **Inline.** Append a `system` message with full definitions in `tools` and omit `content` entirely. Keep this message on subsequent requests. Global and newly added tools coexist. K2 models do not support this mechanism. |

## Definition fields

The common input is a function name, a description, and an argument schema.
Providers differ on which fields are mandatory and which JSON Schema features
they accept. A return schema describes the tool's result, distinct from a
schema constraining the model's final answer.

| Interface | Declaration and controls | Tool return schema |
| --- | --- | --- |
| [OpenAI Responses](https://developers.openai.com/api/docs/guides/function-calling) | Flat `type: function`, `name`, `description`, `parameters`, `strict`. Tool search adds `defer_loading`. | None documented |
| [Google Gemini](https://ai.google.dev/api/caching) | `tools[].functionDeclarations[]` with `name`, `description`, and either `parameters` or `parametersJsonSchema`. Live mode also has `behavior`. | `response` or `responseJsonSchema` |
| [Anthropic Messages](RESEARCH.md#anthropic-messages) | Flat `name`, `description`, `input_schema`. A deferred custom tool adds `defer_loading: true`. | No separate result schema in the tested shape |
| [Qwen via Chat Completions](https://huggingface.co/Qwen/Qwen3.8-Flash-Next/blob/main/chat_template.jinja) | A `function` object with `name`, `description`, and `parameters` inside a tool of type `function`. The server determines schema enforcement. | None documented |
| [Qwen4-35B-A3B encoder](https://huggingface.co/Qwen/Qwen4-35B-A3B/blob/c93e56b88723044caa5fb44d752795e41f7a0cc8/encoding_qwen4.py#L891-L904) | Accepts bare function dictionaries or wrapped functions. Normalizes them to the nested function shape in input order. | No dedicated field documented |
| [Tencent Hy4.1-flash template](RESEARCH.md#tencent-hy41-flash) | Bare or wrapped function objects. Put `defer_loading` inside the function. The renderer strips that field and `strict` from model-visible JSON. | No dedicated field identified |
| [DeepSeek Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/) | Same nested function shape. Optional `strict` for supported beta configurations. | None documented |
| [Kimi Chat Completions](https://platform.moonshot.ai/docs/guide/use-kimi-api-to-complete-tool-calls) | Same nested function shape. Dynamic declarations require all three fields. | None documented |

## Ordering and replay

The APIs accept ordered arrays. None of the reviewed contracts promises
execution priority based on declaration order. Qwen iterates the array,
[DeepSeek's encoder](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214/blob/main/encoding/encoding.py)
collects functions in order, and [Kimi K2.6](https://huggingface.co/moonshotai/Kimi-K2.6/blob/main/chat_template.jinja)
serializes the list together. Exact prompt serialization on hosted endpoints
is generally opaque.

- Preserve tool and schema property order. Keep serialization deterministic.
  Reordering can reduce KV cache reuse even when capabilities are unchanged.
- Keep `name`, `description`, `input_schema`, and optional `output_schema` in
  each block. Require unique active names. Keep handlers outside the ledger.
- Let the profile select native schema fields and loading mechanisms. Where
  return schemas are unsupported, retain them for local validation.
- On replay, reject a late declaration if its position cannot be preserved
  unless the caller explicitly permits moving it upfront. Never expose a
  later definition when replaying a snapshot taken before it was declared.
