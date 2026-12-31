# Model and provider capability matrix

[Design](DESIGN.md) · [Tool definitions](TOOL_DEFINITIONS.md) · [Evidence and retrieval dates](RESEARCH.md)

Use the row for the **model and interface together**. A reference encoder
shows what can be rendered. A hosted endpoint may accept a narrower set of
fields. This matrix describes upstream behavior as reviewed on 2026-12-31.
The Qwen3.8 profile supports text and [manual and automatic tool calls](TOOLS.md) via Chat
Completions. Use the [behavioral probes](evals/README.md) to check a particular
route against the requested feature set.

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

See [Basalt download priorities](BASALT.md) for the next model experiments
and a comparison of all thirteen supported model families.

The [Qwen3.8-Flash-Next test](RESEARCH.md#local-qwen-manual-tool-call)
confirmed a manual tool call and follow-up answer through Bifrost v1.6.6
on Basalt v0.8.0.

#### Hy4.1-Flash on Basalt v0.12.0

##### Chat Completions

The [client comparison](evals/results/2026-12-31-hy41-flash.md) covers 45 probes
at temperature zero. The [appendix](RESEARCH.md#hy41-flash-behavioral-probes)
includes additional controlled checks. Visibility of a label establishes
that the model could read it. These probes do not establish role precedence.

| Behavior | [Via Bifrost v1.6.6](RESEARCH.md#hy41-flash-local-feature-tests) | [Direct Basalt](RESEARCH.md#direct-basalt-tests) |
| --- | --- | --- |
| Read initial and late system and developer labels | 2/2 each | 2/2 each |
| Return a key and value supplied only in the JSON response schema | 2/2 | 2/2 |
| Honor `max_tokens` of 1 and 24 | 16 and 24 returned | 1 and 24 returned |
| Decoded reasoning field | `reasoning` | `reasoning_content` |
| Switch reasoning with `reasoning_effort` | 2/2 | 2/2 |
| Switch reasoning with `chat_template_kwargs.enable_thinking` | 0/2 | 2/2 |
| Prior tool-call reasoning visible with explicit `high` in H5 and H9 | Yes | Yes |
| Recall either reasoning field on text-only history, no tools | 0/2 each | 0/2 each |
| Recall `reasoning_content` with an unused tool or during a tool call, default settings | 2/2 each | 1/2 each, inconclusive |
| Recall `reasoning` during a tool call, default settings | 0/2 | 1/2, inconclusive |
| Parallel calls and reverse-order results | 2/2 each | 2/2 each |
| Recover both tool names | 2/2 | 2/2 |
| Report both submitted tool orders | 0/2 | 0/2 |
| Read a schema-only argument name and enum | 2/2 | 2/2 |
| Make exactly one matching call with default reasoning | 1/4 | 2/4 |
| Make exactly one matching call with `no_think` | 2/2 | 2/2 |
| Disable calls and return the exact fallback | 2/2 | 1/2 |
| Hide a deferred definition upfront | 0/2 | 2/2 |
| Read or call a function supplied via `tool_search_output` | 0/2 each | 0/2 each |
| Call a tool defined inside a later system message | 0/2 | 0/2 |
| Cache reuse on retry, continuation and forks with stable tools | 2/2 each | 2/2 each |
| Cache reuse after changing a final letter or adding an eager tool | 0/2 each | 0/2 each |
| Hide a newly deferred tool and retain cache reuse | 0/2 | 2/2 |

Keep the request-wide tool set stable across forks where possible. Appending
a definition preserves ledger order, but the Chat Completions encoder still
changes the upfront list. Direct Basalt can hide a schema while retaining
cache reuse. Its tested search result could not expose it later.

The default schema call varied across identical requests. Check the number
of calls and validate each argument object before dispatch. Both routes
suppressed calls on every `tool_choice=none` trial. One direct response
missed the exact fallback text.

Tool-turn reasoning recall varied with the prompt and controls. Keep
reasoning when replaying a call, and carry required application state
explicitly. See [the matched replay tests](RESEARCH.md#hy41-flash-behavioral-probes)
for earlier results and the causes of inconclusive verdicts.

##### Responses

The [Responses comparison](evals/results/2026-12-31-hy41-flash-responses.md)
has 57 probes with two trials per route on 2026-12-31. The
[appendix](RESEARCH.md#hy41-flash-responses-probes) records the controls,
token counts and native item shapes. These observations apply to this
model, transport and serving stack.

| Behavior | Via Bifrost v1.6.6 | Direct Basalt |
| --- | --- | --- |
| Supported / unobserved / rejected / inconclusive | 36 / 14 / 1 / 6 | 38 / 11 / 1 / 7 |
| Read top-level instructions and initial or late system and developer labels | 2/2 each | 2/2 each |
| Full item replay with `store=false` | 2/2 | 2/2 |
| Continue using only `previous_response_id` | Rejected twice | Rejected twice |
| Honor `max_output_tokens` of 1 and 24 | 16 and 24 returned | 1 and 24 returned |
| Read a hidden key and value in `text.format.schema` | 2/2 | 2/2 |
| Switch effort and switch reasoning channels | 2/2 each | 2/2 each |
| Recall prior reasoning with no tools, any tested layout | 0/2 each | 0/2 each |
| Recall content with `summary: []` and an unused tool | 0/2 | 2/2 |
| Recall summary with an unused tool | 2/2 | 2/2 |
| Recall prior reasoning during a tool exchange | Inconclusive | Inconclusive |
| Read both function names / follow both declaration orders | 2/2 / 0/2 | 2/2 / 0/2 |
| Call a function with hidden arguments at default effort / `none` | 0/2 / 2/2 | 1/2 / 2/2 |
| Force a named call, require a call or limit parallel calls | 2/2 each | 2/2 each |
| Make parallel calls and associate reversed results by ID | 2/2 each | 2/2 each |
| Hide an upfront function with `defer_loading` | 0/2 | 0/2 |
| First late function via `additional_tools`, including a result | 2/2 | 2/2 |
| Same late call alongside a request-wide function | 0/2 | 0/2 |
| Initiate client search, call a discovered function and use its result | 2/2 | 2/2 |
| Cache reuse on retry, continuation or stable-tool fork | 2/2 each | 2/2 each |
| Cache reuse after adding the first late function or loading one by search | 0/2 each | 0/2 each |

Use full replay with this deployment. Client search is promising for
on-demand discovery. The tested search and first late definition both
exposed usable functions, yet neither preserved a measurable prefix hit
on the loading turn. A stable upfront tool list was the reliable option
for reuse. The [mixed case](evals/responses/inline_tool_cache.md) had high
cache counts but failed the prerequisite that both names be visible.

###### Prompt placement follow-up

Three [additional probes](evals/results/2026-12-31-hy41-flash-placement.md)
isolated rendering behavior on the same deployment. Each ran twice per
route, separately from the 57-probe survey above.

| Measurement | Via Bifrost v1.6.6 | Direct Basalt |
| --- | --- | --- |
| Cached tokens with an exactly matching upfront function before search | 1,687 twice | 1,690 and 1,687 |
| Cached tokens with no function or a changed description | 0 in all trials | 0 in all trials |
| Added input tokens for description padding, one copy / native search | 256 / 512 | 256 / 512 |
| Reuse after switching late user and system roles in either direction | All but one token | All but one token |

The [v0.12.0 adapter](RESEARCH.md#basalt-prompt-placement) re-declares
newly discovered functions and keeps the result text. A later system label
can remain visible after the engine changes the role to user.
