# Model and provider capability matrix

> **KV revalidation.** Cache results before 2026-12-31 14:10 UTC are invalid. [Replacement trials and controls](RESEARCH.md#kv-cache-revalidation) use fresh prefixes on each route.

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
| [Anthropic Messages](RESEARCH.md#anthropic-messages) | Before, documented cache hierarchy | Beta on supported models | Yes, by reference | Yes |
| [Gemini GenerateContent](RESEARCH.md#google) | Unverified | Unverified | Unverified | Unverified |
| [Qwen3.8-Flash-Next template](RESEARCH.md#qwen) | Before, same turn | No | No | No |
| [Qwen3.8-Flash-Next via direct Basalt v0.12.0 Messages](RESEARCH.md#qwen-on-basalt-messages) | Eager tools only | No | Client search with references | Yes, expanded by Basalt |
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
| [Anthropic Messages](RESEARCH.md#anthropic-messages) | Top-level system prompt plus ordered content arrays, with later system messages on supported models | Retain thinking signatures, opaque redacted blocks, tool call IDs and referenced definitions. |
| [Gemini GenerateContent](RESEARCH.md#google) | Separate system instruction and multipart contents | Preserve part order inside grouped content. Function declarations can describe return schemas. |
| [Qwen3.8](RESEARCH.md#qwen) | One leading system message in the reference template | Pair reasoning with the answer. Thinking preservation defaults on. |
| [Qwen4](RESEARCH.md#qwen) | Later system turns allowed. Developer becomes system. | Preserve separate turns. Accepting later instructions does not imply accepting later tools. |
| [Hy4.1-flash](RESEARCH.md#tencent-hy41-flash) | Later system text allowed. Developer authority unverified. | Keep call IDs and result order. Thinking preservation defaults on with tools and off without them. |
| [DeepSeek V4.1 encoder](RESEARCH.md#deepseek) | Later system turns can carry tools | Keep definitions attached to their declaring turn. |
| [Kimi K3+](RESEARCH.md#kimi) | A dynamic tool message has no content field | Replay the full declaration at the original position to keep it available. |

For schema fields and return types see [definition fields](TOOL_DEFINITIONS.md#definition-fields).
For decisions about automatic execution see [tool binding](TOOLS.md).

### Local Basalt deployments

**Use direct Messages for native deferred discovery on these deployments.**
Each model made four correct loading calls with reuse, two with a deferred
definition supplied upfront and two with the definition first supplied
after search. Through Bifrost, the model could read the predeclared
description early. Waiting until after search produced six correct calls
across the three models, each with zero cache reads.

| Model · Basalt v0.12.0 | Direct Messages · reads as % of loading input | Bifrost Messages · first declared after search | Responses native search · direct and Bifrost |
| --- | --- | --- | --- |
| [Hy4.1-Flash](evals/results/2026-12-31-hy41-flash-messages.md) | 94.4–94.6% | 0/2 hits | [0/4 hits](evals/results/2026-12-31-hy41-flash-responses.md#reported-tokens) |
| [Qwen3.8-Flash-Next](evals/results/2026-12-31-qwen38-flash-next-messages.md) | 93.9–94.3% | 0/2 hits | [0/4 hits](evals/results/2026-12-31-qwen38-flash-next-responses.md#reported-tokens) |
| [Muse-Glimmer-1.5](evals/results/2026-12-31-muse-glimmer-15-messages.md) | 95.3–95.5% | 0/2 hits | [0/4 hits](evals/results/2026-12-31-muse-glimmer-15-responses.md#reported-tokens) |

The [next turn after the lookup](evals/messages/reference_continuation_cache.md)
reused the expanded prompt in all 12 Messages trials. A miss when adding a
tool can therefore be a one-turn cost. These are endpoint counters on this
stack. The [research appendix](RESEARCH.md#kv-cache-revalidation) records
the controls and thresholds.

See [Basalt download priorities](BASALT.md) for the next model experiments
and a comparison of all thirteen supported model families.

The [Qwen3.8-Flash-Next test](RESEARCH.md#local-qwen-manual-tool-call)
confirmed a manual tool call and follow-up answer through Bifrost v1.6.6
on Basalt v0.8.0.

#### Client-side tool loading

[Chat Completions and Responses trials](evals/results/2026-12-31-client-discovery.md)
on all three models verified description access with cache reuse in 21/24
trials. No basic or typed invocation passed. For this stack, use direct
Messages when the model needs to call a discovered function by name.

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
| Reuse an identical prompt or continue with a new turn | 2/2 each | 2/2 each |
| Reuse after changing one final letter or adding an eager function | 0/2 each | 0/2 each |
| Reuse a fork with unchanged tools | 1/2, inconclusive | 2/2 |
| Hide a new deferred tool and reuse the prefix | 0/2 | 2/2 |

One stable-tool control through Bifrost produced a call instead of
the requested acknowledgement. That trial has no follow-up count.
Direct Basalt hid the deferred tool and reused the prefix, but the tested
Chat Completions search format could not subsequently expose it.
See the [replacement counts](evals/results/2026-12-31-hy41-flash.md#reported-tokens).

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
| Supported / unobserved / rejected / inconclusive | 35 / 14 / 1 / 7 | 38 / 11 / 1 / 7 |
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
| Reuse an identical prompt or continue with a new turn | 2/2 each | 2/2 each |
| Reuse a fork with unchanged tools | 1/2, inconclusive | 2/2 |
| Reuse when adding the first late function or discovering one by search | 0/2 each | 0/2 each |

Use full replay with this deployment. The [new cache results](evals/results/2026-12-31-hy41-flash-responses.md#reported-tokens)
show correct calls and zero cache reads on all four search loading turns.
The [mixed late-tool case](evals/responses/inline_tool_cache.md) had high
read counts where measured, but no trial met both behavioral prerequisites.

###### Prompt placement follow-up

The [three placement checks](evals/results/2026-12-31-hy41-flash-placement.md)
share the new cache batch and are separate from the 57 rows above.

| Measurement | Via Bifrost v1.6.6 | Direct Basalt |
| --- | --- | --- |
| Reads with the exact upfront lookup before search | 1,691 and 1,690 | 1,692 and 1,690 |
| Reads with a missing function or a same-name decoy | 0 in all trials | 0 in all trials |
| Extra tokens for description padding, one location / native search | 256 / 512 | 256 / 512 |
| Swapping a late system and user role in either direction | All but one token | All but one token |

The [v0.12.0 adapter](RESEARCH.md#basalt-prompt-placement) re-declares
newly discovered functions and keeps the result text. A later system label
can remain visible after the engine changes the role to user.

##### Messages

The [comparison across routes](evals/results/2026-12-31-hy41-flash-messages.md)
used client-managed search with a deferred declaration and a reference
in the tool result. The [research appendix](RESEARCH.md#hy41-flash-messages-probes)
separates the measured behavior from the implementation evidence.

| Hy4.1-Flash · two trials | Via Bifrost v1.6.6 | Direct Basalt |
| --- | --- | --- |
| Plain name in place of a reference | Secret visible 2/2 | Exact `NONE` 1/2, inconclusive |
| Load just the requested subset | 0/2 | 2/2 |
| Complete search, referenced lookup and result | Failed hiding check | 2/2 |
| Cache reads / input on the loading turn, predeclared | Failed hiding check | 1,720/1,819 and 1,717/1,818 |
| Same measurement, first declared after search | 0/1,747 and 0/1,748 | 1,718/1,820 and 1,714/1,815 |
| Cache reads after sending the lookup result, long definition | 1,746/1,765 and 1,751/1,770 | 1,752/1,771 and 1,751/1,770 |
| Added tokens when hidden / referenced, per 256 tokens of description | 256 / 256 | 0 / 256 |
| Only matching prime in the search cases | Exact eager function | No lookup |
| Fixed dispatcher with correct nested arguments and reuse | 2/2 | 2/2 |

Use [direct Messages](PROVIDERS.md#deferred-discovery) on this deployment
to add a function by reference while keeping the original prefix. Through
Bifrost, [fixed dispatch](evals/messages/dispatch_cache.md) worked with
a schema returned as ordinary tool data. The application must authorize
each operation and validate the nested arguments before execution.

#### Qwen3.8-Flash-Next on Basalt v0.12.0

The [Messages survey](evals/results/2026-12-31-qwen38-flash-next-messages.md)
and [Responses follow-up](evals/results/2026-12-31-qwen38-flash-next-responses.md)
use the current multi-model deployment. They are separate from the
earlier v0.8.0 tool call. See [the independent repeat](RESEARCH.md#qwen38-flash-next-on-basalt-v0120)
for the additional replay, dispatch and placement trials.

| Check | Via Bifrost v1.6.6 | Direct Basalt |
| --- | --- | --- |
| Messages · supported / unobserved / rejected / inconclusive | 24 / 17 / 1 / 3 | 40 / 3 / 0 / 2 |
| Load a predeclared function by reference with reuse | Already visible | 2/2 |
| First supply the function after search, reads / input | 0/1,907 and 0/1,906 | 1,849/1,964 and 1,857/1,970 |
| Reuse the loaded definition after a result | 2/2 | 2/2 |
| Only matching search prime | Exact eager function | No lookup |
| Fixed dispatcher, including repeat | 2/4, inconclusive | 4/4 |
| Recall synthetic thinking, text / unused tool / tool exchange, including repeat | 0/4 each | 3/4, 4/4, 4/4 |
| Responses · use the discovered function with a prefix hit | Correct calls, zero reads | Correct calls, zero reads |
| Responses · description cost, single placement / native search | 256 / 512 | 256 / 512 |
| Responses · swap late system and user roles | All but seven tokens reused | All but seven tokens reused |

The Responses placement controls were inconclusive on both routes. Every
completed comparison matched the exact eager prime, but only three of
eight attempts completed. The Messages placement test passed its
controls in all four attempts.

#### Muse-Glimmer-1.5 on Basalt v0.12.0

The [Messages survey](evals/results/2026-12-31-muse-glimmer-15-messages.md)
uses the calibrated continuation check. The [Responses report](evals/results/2026-12-31-muse-glimmer-15-responses.md)
covers 11 focused checks. See the [repeat and calibration](RESEARCH.md#muse-glimmer-15-on-basalt-v0120).

| Check | Via Bifrost v1.6.6 | Direct Basalt |
| --- | --- | --- |
| Messages · supported / unobserved / rejected / inconclusive | 21 / 18 / 1 / 5 | 35 / 4 / 0 / 6 |
| Select only the referenced definitions | 0/2 | 2/2 |
| First supply the function after search, reads / input | 0/2,272 and 0/2,275 | 2,258/2,368 and 2,260/2,372 |
| Reuse the loaded definition after a result | 2/2 | 2/2 |
| Only matching search prime | Exact eager function | No lookup |
| Fixed dispatcher with nested arguments and reuse | 2/2 | 2/2 |
| Turn off thinking in Messages or Responses | 0/2 each | 0/2 each |
| Responses · read late system label, including repeat | 2/4 | 2/4 |
| Responses · recover a schema-only answer, read assistant text plus call, issue parallel calls, associate reversed results | 2/2 each | 2/2 each |

Muse differed from Hy4.1 and Qwen on [late roles](evals/responses/late_system_user_cache.md).
All five complete bidirectional comparisons missed in both directions
while reading the correct labels. The remaining three comparisons had
failed controls or label checks. The result is consistent with distinct
role rendering. It cannot establish instruction precedence.
