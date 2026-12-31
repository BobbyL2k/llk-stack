# Model and provider capability matrix

[Design](DESIGN.md) · [Tool definitions](TOOL_DEFINITIONS.md) · [Evidence and retrieval dates](RESEARCH.md)

Use the row for the **model and interface together**. A reference encoder
shows what can be rendered. A hosted endpoint may accept a narrower set of
fields. This matrix describes upstream behavior as reviewed on 2026-12-31.
The Qwen3.8 profile supports text and [manual and automatic tool calls](TOOLS.md) via Chat
Completions. Automatic dispatch and the other profiles remain proposals.

## Tool availability

**Inline** means the application can place a new schema at a chosen point
without a preceding search. **Search** means a tool result can introduce a
schema. **Deferred** means an earlier declaration can stay out of the initial
prompt. Changing the request-wide list between calls counts as none of these.
“Unverified” means the cited source does not establish the capability.

| Model / interface | Initial tools relative to caller system text | Inline | Search | Deferred |
| --- | --- | --- | --- | --- |
| [OpenAI Responses](RESEARCH.md#openai) | Unverified | Yes, developer item | Yes, client search | Yes |
| [Gemini GenerateContent](RESEARCH.md#google) | Unverified | Unverified | Unverified | Unverified |
| [Qwen3.8-Flash-Next template](RESEARCH.md#qwen) | Before, same turn | No | No | No |
| [Qwen4-35B-A3B encoder](RESEARCH.md#qwen) | Before, in the generated effort turn | No | No | No |
| [Tencent Hy4.1-flash template](RESEARCH.md#tencent-hy41-flash) | Before, same turn | No | Yes, tool result parts | Yes |
| [DeepSeek V4.1 Flash 1214 encoder](RESEARCH.md#deepseek) | After, same turn | Yes, system message | Unverified | Unverified |
| [DeepSeek hosted Chat Completions](RESEARCH.md#deepseek) | Leading prompt, exact order unverified | No | No | No |
| [DeepSeek Flash hosted Responses](RESEARCH.md#deepseek) | Unverified | No documented direct insertion | Yes, client search | Supply schema at search time |
| [DeepSeek Flash Anthropic-compatible API](RESEARCH.md#deepseek) | Unverified | Only references to declared tools | References only | Yes |
| [Kimi K2.6 template](RESEARCH.md#kimi) | Before, separate declaration | No | No | No |
| [Kimi K3+ hosted API](RESEARCH.md#kimi) | Unverified | Yes, system message without content | App-managed via inline insertion | No documented declaration flag |

DeepSeek excludes `deepseek-v4-pro` from its hosted deferred-loading support.
For Kimi K3, a harness can withhold the definition entirely until insertion.
For Hy4.1, a `tool_search_output` part belongs inside a tool result. An
arbitrary late ledger definition cannot safely be turned into a fictitious
tool call. Preserve its original position or signal incompatibility.

## Session and replay behavior

| Model / interface | Instructions and history | What the adapter must preserve |
| --- | --- | --- |
| [OpenAI Responses](RESEARCH.md#openai) | Ordered items or a previous response ID | Replay output items, including search items, in order. Visible text alone loses state. |
| [Gemini GenerateContent](RESEARCH.md#google) | Separate system instruction and multipart contents | Preserve part order inside grouped content. Function declarations can describe return schemas. |
| [Qwen3.8](RESEARCH.md#qwen) | One leading system message in the reference template | Pair reasoning with the answer. Thinking preservation defaults on. |
| [Qwen4](RESEARCH.md#qwen) | Later system turns allowed. Developer becomes system. | Preserve separate turns. Accepting later instructions does not imply accepting later tools. |
| [Hy4.1-flash](RESEARCH.md#tencent-hy41-flash) | Later system text allowed. Developer authority unverified. | Keep call IDs and result order. Thinking preservation defaults on with tools and off without them. |
| [DeepSeek V4.1 encoder](RESEARCH.md#deepseek) | Later system turns can carry tools | Keep definitions attached to their declaring turn. |
| [Kimi K3+](RESEARCH.md#kimi) | A dynamic tool message has no content field | Replay the full declaration at the original position to keep it available. |

For schema fields and return types see [definition fields](TOOL_DEFINITIONS.md#definition-fields).
For decisions about automatic execution see [tool binding](TOOLS.md).

### Local Basalt deployments

The [Qwen3.8-Flash-Next test](RESEARCH.md#local-qwen-manual-tool-call)
confirmed a manual tool call and follow-up answer through Bifrost v1.6.6
on Basalt v0.8.0.

#### Hy4.1-Flash on Basalt v0.12.0

| Capability | [Via Bifrost v1.6.6](RESEARCH.md#hy41-flash-local-feature-tests) | [Direct Basalt](RESEARCH.md#direct-basalt-tests) |
| --- | --- | --- |
| Reasoning controls and later system instructions | Yes | Yes |
| Returned reasoning field | `reasoning` | `reasoning_content` |
| Prior tool-call reasoning visible with `high` | Yes | Yes |
| Parallel calls and reverse-order results | Yes | Yes |
| Hide a deferred definition upfront | No | Yes |
| Introduce a schema via `tool_search_output` | No | No |

Declare callable tools upfront on both routes. Direct Basalt can hide
a schema, but the tested search result could not expose it later.
