# Provider integrations and profiles

[Back to the client design](DESIGN.md) · [Research appendix](RESEARCH.md) · [Capability matrix](CAPABILITIES.md)

## ChatCompletion

The [HTTP client](../src/llk_stack/llm_client/backends/chat_completion.py)
accepts a server root or a base URL ending in `/v1`. It calls
`/v1/chat/completions`. Choose the profile explicitly because a server
may expose a model under an alias.

```python
from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.core import Instruction, Text
from llk_stack.llm_client.profiles.qwen import Qwen38FlashNext


async def ask(url: str, model: str, key: str, question: str) -> str:
    async with ChatCompletion(
        base_url=url, model=model, api_key=key, profile=Qwen38FlashNext()
    ) as client:
        session = client.session()
        session.append(Instruction("system", "Be concise."), Text("user", question))
        return (await session.generate()).text
```

The [local example](../examples/local.py) also demonstrates saving and
restoring a conversation. Without an explicit profile, the generic
chat profile handles text and instructions and omits reasoning on decode.

### Configurable Chat profile

Use [`ChatCompletionProfile`](../src/llk_stack/llm_client/profiles/chat_completion.py)
for a deployment with its own mix of behaviors. The [probe CLI](PROFILES.md)
suggests constructor arguments for this profile, `ResponsesProfile` or
`MessagesProfile`. Keep a configuration per route without subclassing.

- `reasoning_field` selects `reasoning_content` or `reasoning` for replay.
  The default `None` retains decoded thinking in the ledger only.
- `instruction_policy` defaults to `"strict"`, allowing a single initial
  system message. `"client"` converts other instructions to user text on
  the wire. `"api"` forwards the original roles. Both preserve the ledger.
- Tools are declared upfront by default. With `tool_loading_policy="client"`,
  `deferred_tools` selects names for [client expansion](TOOLS.md#client-side-tool-loading).
  The profile validates pending calls, result IDs and incomplete thinking.
- `request_options` adds deployment-specific options. Model, messages, tools,
  streaming and token limits belong to the backend.

### Configurable probe profile

The [evaluation suite](evals/README.md) uses [ProbeProfile](../src/llk_stack/llm_client/profiles/probe.py)
with the same ChatCompletion backend and tool encoding as the Qwen profile.
It forwards system and developer messages in place and deliberately permits
synthetic histories. Use it only for controlled tests. Production sessions
should select a profile with appropriate validation.

- `reasoning_field` chooses the field used to replay a Thinking block.
  Returned thinking records the decoded field name separately from its text.
- `inline_tools` puts named definitions into system turns at their ledger position.
  With the default API policy, `deferred_tools` sets `function.defer_loading` on selected upfront tools.
- A `SearchOutput` block encodes a JSON list of declarations as a structured
  `tool_search_output` part in a tool reply.
- `request_options` supplies fields such as `reasoning_effort`, `tool_choice`
  or `response_format`. Model, messages, tools, token budget and streaming
  are reserved for the backend.

### Qwen3.8-Flash-Next

The [Qwen profile](../src/llk_stack/llm_client/profiles/qwen.py) targets
servers accepting `chat_template_kwargs`. The [model card](https://huggingface.co/Qwen/Qwen3.8-Flash-Next)
describes the thinking controls.

- `enable_thinking` and `preserve_thinking` both default to `True`.
- `reasoning_effort` accepts `"low"`, `"medium"`, or `"xhigh"` when thinking
  is enabled. Leave it unset to use the server default.
- The profile reads `reasoning_content` or `reasoning` into a `Thinking`
  block. On replay it pairs that block with the answer in one assistant
  message. A `Thinking` block can be followed by model text or a tool call.
  Generation stays blocked while thinking is incomplete or tool results
  are outstanding. Serialized ledgers contain the
  thinking text even though `result.text` excludes it.

The [reference template](https://huggingface.co/Qwen/Qwen3.8-Flash-Next/blob/main/chat_template.jinja)
allows one initial system instruction. Set `instruction_policy` to control
how the profile handles developer instructions and later system instructions.

| Policy | Behavior |
| --- | --- |
| `"strict"` (default) | Reject the entire append or import before changing session state. |
| `"client"` | Send a user message in the same position, lowering the instruction’s authority. |
| `"api"` | Send the original role and let the server decide how to handle it. |

Both permissive policies preserve the original instruction in the ledger.

The Qwen profile supports [manual and automatic tool calls](TOOLS.md). It renders upfront
definitions in declaration order. The default `tool_loading_policy="strict"`
rejects late definitions. [Client loading](TOOLS.md#client-side-tool-loading)
allows selected definitions to arrive alongside a search reply. Adjacent
thinking, optional model text, and calls form a single assistant message.
Each result is a separate tool message with its matching call ID.

### Qwen4 research

The [Qwen4-35B-A3B reference encoder](RESEARCH.md#qwen) accepts later system
text and maps developer messages to system turns. Its effort choices are
`off`, `low`, `high`, and `xhigh`, with `high` as the default. Tool declarations
still go into the first system turn. See [initial placement](TOOL_DEFINITIONS.md#where-do-initial-tool-definitions-appear).
The library has no Qwen4 profile yet.

### Tencent Hy4.1-flash research

The [reference template and local render](RESEARCH.md#tencent-hy41-flash)
support deferred functions and schema delivery through tool replies. For
example, the following content part belongs in the search tool's result.

```json
{
  "type": "tool_search_output",
  "tools": [
    {
      "name": "stock",
      "description": "Look up inventory by SKU.",
      "parameters": {
        "type": "object",
        "properties": {"sku": {"type": "string"}},
        "required": ["sku"]
      }
    }
  ]
}
```

This illustrates the template input. Confirm that the serving endpoint
accepts structured tool content before using it. The library does not yet
implement a Hy4.1 profile.

### Native state and branching

ChatCompletion caches encoded messages. A fork copies the lists of references
and shares immutable blocks and encoded bytes. Trimming rebuilds the retained
prefix for histories with tool definitions or grouped messages. Otherwise
the client discards the suffix directly.

## Responses

The [HTTP client](../src/llk_stack/llm_client/backends/responses.py) posts
to `/v1/responses` using a server root or a base URL ending in `/v1`.
The [two-turn example](../examples/local_responses.py) runs on both
[Basalt routes](CAPABILITIES.md#responses). No provider SDK is required.

```python
from llk_stack.llm_client.backends.responses import Responses
from llk_stack.llm_client.core import Text
from llk_stack.llm_client.profiles.responses import ResponsesProfile


async def ask(url: str, model: str, key: str, question: str) -> str:
    profile = ResponsesProfile(request_options={"reasoning": {"effort": "none"}})
    async with Responses(
        base_url=url, model=model, api_key=key, profile=profile
    ) as client:
        session = client.session()
        session.append(Text("user", question))
        return (await session.generate(max_output_tokens=512)).text
```

The example sets a Basalt reasoning option. Omit `profile` for the route's
defaults. The [profile](../src/llk_stack/llm_client/profiles/responses.py)
also accepts request options such as `temperature`, `text.format` and
`tool_choice`. Options are client settings. Append `Instruction` blocks
for instructions that should travel with the exported history.

Responses defaults to `tool_loading_policy="api"`, which sends
`defer_loading` for selected definitions. [Client loading](TOOLS.md#client-side-tool-loading)
expands references into ordinary function outputs instead.

### Continuation and replay

- **Full replay is the default.** Each append encodes only the new items.
  The client sends `store=false`, the full input and request-wide tools.
  It retains generated items in order, including their IDs and metadata.
  A fork shares immutable bytes. Trimming retains only the prefix and
  recalculates outstanding calls.
- **Stored continuation is opt-in.** On a server with response storage,
  `ResponsesProfile(use_previous_response_id=True)` requests `store=true`.
  After the first answer, the client sends the parent ID and new items.
  Each fork advances independently. Trim or export and restore to start
  fresh from retained blocks. A missing or rejected ID fails the request.
  [Basalt v0.12.0](RESEARCH.md#basalt-responses-interface) rejected ID-only
  continuation on both routes.
- **Output stays ordered.** Assistant messages, reasoning and
  [function calls](TOOLS.md#responses-function-calls) can interleave.
  `result.text` contains visible text only. Inspect `finish_reason` before
  using a partial answer. A token limit maps to `length`, a refusal to
  `content_filter`. Malformed or truncated calls cannot reach handlers.

### What survives export

Plain `reasoning.content` becomes a shared `Thinking` block. A summary,
encrypted payload or mixed reasoning item uses the Responses-specific
`ReasoningItem`. Treat both as sensitive, including serialized ledgers.
Basalt can put raw thinking in the summary channel. The optional
`omit_empty_reasoning_summary=True` removes `summary: []` only alongside
populated, unencrypted content on replay. See the
[matched field tests](RESEARCH.md#hy41-flash-responses-probes).

```python
from llk_stack.llm_client.core import Ledger
from llk_stack.llm_client.profiles.responses import ReasoningItem
from llk_stack.llm_client.tools import TOOL_BLOCKS

history = Ledger.from_bytes(data, extensions=(*TOOL_BLOCKS, ReasoningItem))
restored = client.session(history.for_target(client.block_set))
```

Export preserves the conversation, including call IDs. Native message
annotations, response cursors and transport settings stay with the live
session. Configure the same tool placement on restoration when needed.

This initial transport supports non-streaming text and function calls.
It rejects unrecognized output items before updating the session. Native
client tool search is experimental in the
[Responses probes](evals/responses/README.md). Hosted tools, media,
background execution and streaming are outside this implementation.

On Basalt v0.12.0 with Hy4.1, search can change the initial tool list
and add a second copy of the definition in the result. Keep the original
ledger order even when a route changes the rendered prefix. See the
[placement comparison](evals/results/2026-12-31-hy41-flash-placement.md).

## Messages

The [Messages client](../src/llk_stack/llm_client/backends/messages.py)
posts non-streaming requests to `/v1/messages` with `x-api-key` and
`anthropic-version`. The default version is `2023-06-01` for compatible
servers. The constructor accepts a version override and a default
`max_tokens` of 2,048. A per-generation limit takes precedence.
Use a server root, a base ending in `/v1`, or Bifrost's `/anthropic` base.
See [connections](CONNECTIONS.md) for the local setup.

```python
from llk_stack.llm_client.backends.messages import Messages
from llk_stack.llm_client.core import Instruction, Text


async def ask(url: str, model: str, key: str, question: str) -> str:
    async with Messages(base_url=url, model=model, api_key=key) as client:
        session = client.session()
        session.append(Instruction("system", "Be concise."), Text("user", question))
        return (await session.generate(max_output_tokens=800)).text
```

The [profile](../src/llk_stack/llm_client/profiles/messages.py) groups
consecutive parts by role. Initial system text goes into the top-level
`system` array. A later system message follows a user turn and precedes
the next assistant turn. Model support varies. Developer instructions
have no mapping. Adjacent assistant text, thinking and `tool_use` parts
stay ordered. Corresponding `tool_result` parts begin the next user turn.

Appending validates the whole batch and encodes only new parts. Forks
share immutable bytes and copy mutable indexes. Trimming rebuilds from the
retained ledger, including pending call IDs and which tools have loaded.
Generation requires a user turn, optionally followed by a system message,
and no pending tool calls. Full native history travels on every request.

### Deferred discovery

Supply `MessagesProfile(deferred_tools=frozenset({"stock"}))` to mark
the ordinary `stock` definition with `defer_loading: true`. When the
model calls your search function, append a `ToolReferenceResult` using
the actual call ID and one or more declared deferred names. The
[example](../examples/local_messages.py) binds the inventory function
separately. Unknown names, duplicate calls, references to eager tools
and attempts to invoke an unloaded tool fail locally.

Definitions go in request-wide `tools` in ledger order. After the first
conversation message, an explicitly named deferred tool remains deferred.
For all other late definitions, choose a policy.

| `late_tools` | Effect |
| --- | --- |
| `"reject"` (default) | Reject the append before changing the session. |
| `"defer"` | Permit names unknown at client creation. Supply a reference before invocation. |
| `"eager"` | Allow the new definition to move into the initial tool list and change the prefix. |

The [Hy4.1 measurements](evals/results/2026-12-31-hy41-flash-messages.md)
show why reference behavior needs testing for each route.
Deferral controls prompt placement. An upstream receives the full schema
whenever it is present in the request.

### Replay and results

Unsigned thinking maps to `Thinking`. A signed or redacted block uses
`ThinkingPart`, which retains the native payload but stays out of visible
text. Restore with the same placement profile. For a ledger that uses
shared tools and native thinking, the decoder is explicit.

```python
from llk_stack.llm_client.core import Ledger
from llk_stack.llm_client.profiles.messages import ThinkingPart
from llk_stack.llm_client.tools import TOOL_BLOCKS

history = Ledger.from_bytes(data, extensions=(*TOOL_BLOCKS, ThinkingPart))
session = client.session(history.for_target(client.block_set))
```

`usage.input_tokens` sums uncached input, cache reads and cache writes.
`usage.cached_tokens` counts reads only. Missing counters remain unknown.
The native result also exposes the message ID, stop reason, stop sequence
and cache creation count. A truncated tool call or unknown output part
fails before any block is appended or handler runs. Hosted search, media
and streaming are outside this transport. The [Messages probes](evals/messages/README.md)
use a separate permissive profile with no handlers.

## Typed block extensions

A profile can declare `ChatProfile[MyHint]` or a union such as
`ChatProfile[MyHint | MyAttachment]`. The types in this union must derive from
`ExtensionBlock`. Implement encoding and decoding for the profile's format.
The [test profile](../tests/test_extensions.py) shows this with a synthetic
hint. No production model needs that hint.

- `ChatCompletion` infers the block union from the profile. Its sessions
  accept `Block | B`. The default `B` is `Never`, leaving only core blocks.
  Forks, results, and exported ledgers carry the same type.
- Declare the supported classes in `block_types`. The generic chat profile
  supports `Instruction` and `Text`. The Qwen profile also accepts `Thinking` and `ToolBlocks`.
  The runtime check can restrict even core blocks that share a static type.
- Give each extension a unique, namespaced `kind`. Use a frozen dataclass
  with JSON-compatible constructor fields and validate them on construction.
  To restore it, supply `Ledger.from_bytes(data, extensions=(MyHint,))`.
  No classes are imported from names in the serialized data.

### Checking compatibility

Pass the target's `block_set` to a live session or an immutable ledger.
The profile provides it without opening a connection. A configured
`ChatCompletion` client also exposes its effective `block_set`.

```python
target = Qwen38FlashNext(instruction_policy="strict").block_set
can_replay = session.compatible(target)
```

Compatibility checks the blocks actually present and the target's append
rules for the whole history. It does not contact the server or re-encode
messages. A later system instruction fails strict Qwen validation but passes
under the API policy. A trailing thinking block is valid history even though
the session cannot generate until the caller completes or trims it.

Use `snapshot.for_target(client.block_set)` when handing a broadly typed
ledger to a narrower client. This validates the snapshot, returns the same
object with the target's type, and raises on mismatch. The check never
drops or rewrites blocks. A live session can change after a boolean check.

## Other integration options

The current transports use HTTP. SDK adapters could also retain native state.

- [Google Gen AI](https://googleapis.github.io/python-genai/) can group
  several parts into one content object.
- [OpenAI Responses](https://developers.openai.com/api/docs/guides/conversation-state/)
  can continue from a response ID plus pending inputs.

Choose the integration by how the model is served. Keep the SDK optional
and its types private to the adapter.

- **Managed APIs.** Prefer official SDKs for authentication, signing, and
  streaming. Retain reusable request objects where safe. Accept a caller's
  SDK client for custom configuration. Its creator owns shutdown.
- **Self-hosted servers.** Use direct HTTP for a documented protocol when
  the SDK adds little. Cache encoded fragments when the wire format allows.
  If the server applies a chat template, send structured input. If it expects
  a prompt, the adapter applies the matching template once.
- **Local runtimes.** Call the runtime directly. Retain token buffers or
  checkpoints when the runtime exposes them and supports safe reuse.
