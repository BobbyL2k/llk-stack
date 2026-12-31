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

### Qwen3.8-Flash-Next

The [Qwen profile](../src/llk_stack/llm_client/profiles/qwen.py) targets
servers accepting `chat_template_kwargs`. The [model card](https://huggingface.co/Qwen/Qwen3.8-Flash-Next)
describes the thinking controls.

- `enable_thinking` and `preserve_thinking` both default to `True`.
- `reasoning_effort` accepts `"low"`, `"medium"`, or `"xhigh"` when thinking
  is enabled. Leave it unset to use the server default.
- The profile reads `reasoning_content` or `reasoning` into a `Thinking`
  block. On replay it pairs that block with the answer in one assistant
  message. After `Thinking`, only model text may follow, even across
  appends. All policies reject generation until the caller supplies that
  text or trims the block. Serialized ledgers contain the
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
and shares immutable blocks and encoded bytes. Trimming can discard a suffix
directly when each block maps to a separate message. If blocks were grouped,
the client rebuilds the retained prefix.

## Other integration options

The following SDKs illustrate possible adapters. Neither is implemented yet.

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
