# LLM client design · Draft 6

**Build a conversation once. Extend it cheaply on the same backend. Export
it when you need to save, edit, or move it.**

## 1. One history, two representations

The application works with a stateful **Session**. It behaves like a ledger
bound to one backend. Appending a block updates the conversation and gives
the backend a chance to extend its prepared input. Generating appends the
model's output to that same conversation.

- **Ledger** is the portable value. It records ordered, immutable blocks,
  independent of any SDK. A snapshot can be serialized or
  reorganized without a live client.
- **Session** owns one conversation's current ledger and reusable native
  state, such as SDK objects, encoded fragments, or a continuation handle.
  The adapter chooses the representation that fits its backend.
- **Client** is the abstract base for providers. Concrete clients such as
  `ChatCompletion` own connections and create independent sessions.

Keeping shared resources separate lets callers fork a conversation without
copying a connection pool or sharing mutable history across requests.

### What counts as context?

Each block has a kind, a source, and a payload. References connect related
blocks. Instructions, images, text, tool definitions, calls, and results
can all appear in sequence. A message is one way to group them for a provider.

```text
Ledger         [instruction][image A][question][image B][answer]
Native state   [settings]   [user content with 3 parts] [model content]
```

Keep the original blocks alongside prepared state. Here the adapter grouped
three blocks and moved the instruction. Reconstructing the original ledger
from the native request could lose boundaries or order. Retaining both
costs memory, so share immutable payloads and allow native state to be evicted.

---

## 2. Calling the library

Proposed async Python API. The session is the only object the conversation
loop needs. Appending prepares local state. Only generation invokes the model.

```python
from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.core import Instruction, Ledger, Text


async def review(url: str, model: str, key: str, patch: str) -> bytes:
    async with ChatCompletion(base_url=url, model=model, api_key=key) as client:
        session = client.session()
        session.append(
            Instruction(source="developer", text="Review for correctness."),
            Text(source="user", text=patch),
        )
        first = await session.generate(max_output_tokens=800)
        print(first.text)

        branch = session.fork()
        branch.append(Text(source="user", text="Suggest a fix."))
        await branch.generate()

        session.append(Text(source="user", text="Which test catches it?"))
        second = await session.generate()
        print(second.text)
        return session.export().to_bytes()
```

The saved conversation contains the test discussion. The proposed fix
belongs only to the branch. Each successful call commits its ordered
output blocks once. The result exposes those blocks, display text, finish
reason, usage, and diagnostics. Callers should never reappend the result.

### Resume on another backend

```python
async def resume(data: bytes, url: str, model: str, key: str) -> str:
    history = Ledger.from_bytes(data)
    async with ChatCompletion(base_url=url, model=model, api_key=key) as client:
        session = client.session(history)
        session.append(Text(source="user", text="Write that test."))
        return (await session.generate()).text
```

Binding prepares the imported history once for the new backend. In memory,
pass `session.export()` directly to another client without serializing it.

---

## 3. Updating native state

In `Client[P]` and `Session[P]`, `P` represents the entire native state of
one session. Only the provider knows how blocks map to it. ChatCompletion
keeps encoded messages. [Google Gen AI](https://googleapis.github.io/python-genai/)
can group several parts into one content object. [OpenAI Responses](https://developers.openai.com/api/docs/guides/conversation-state/)
can continue from a response ID plus pending inputs.

ChatCompletion profiles define request options and message conversion.
Select `Qwen38FlashNext()` explicitly for [Qwen3.8-Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next).
It stores returned reasoning as a `Thinking` block and pairs it with the
answer in one assistant message on replay. Serialized ledgers include
thinking even though `result.text` only displays the answer.

### Example with a long document

1. **Start.** Prepare the instruction, document, and question once. Send
   the request. Decode the answer into ledger blocks and retain its native
   form if the provider accepts it as subsequent input.
2. **Follow up.** Append a question. Reuse the prepared document. If the
   endpoint groups adjacent blocks into messages, rebuild just the affected
   final group. Avoid walking the whole ledger to find what changed.
3. **Fork.** Call `branch = session.fork()` before asking a different
   question. Both sessions share the client. ChatCompletion copies the
   two lists of references and reuses immutable blocks and encoded bytes.
   Either session can continue independently once the fork returns.
4. **Trim.** Save `n = len(session.blocks)` before a batch of appends or a
   generation. The read-only view stays live, while n records the count.
   Call `session.trim(n)` to keep the first n ledger blocks. By default,
   the provider rebuilds state from that prefix. ChatCompletion discards
   the suffix directly when each block maps to a separate message.
5. **Rewrite.** Edit a snapshot with `ledger.replace(start, stop, blocks)`
   and bind the result to a new session. A full rebuild is acceptable here.
   Validate references so edits cannot leave a result without its call.

An adapter may defer preparation until generation and combine pending
appends. If a change affects global settings or the backend cannot safely
reuse state, rebuild from the earliest affected boundary, even from zero.
A failed update must never leave stale state marked current.

### Commit and recovery

Allow one writer per session. Reject edits during generation. Stream events
can be displayed immediately, but commit only a completed result. On failure
or cancellation, keep the caller's input, discard partial output, and
invalidate any remote handle whose position is uncertain.

### Export contract

Export returns an immutable snapshot without converting native objects back
to blocks. Version the serialized format and preserve order, sources, payloads,
and references. Exclude credentials, connections, and cache handles. Preserve
required provider-specific continuation data as tagged opaque blocks. A new
backend must identify unsupported blocks before sending. A portable record
does not guarantee that every backend can resume it.

---

## 4. Backend choices and cache behavior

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

### Two separate performance goals

**Client work.** For ordinary appends, aim for preparation cost proportional
to the new blocks plus any affected trailing group. An SDK may still validate
and serialize the entire request. A stateless endpoint may require sending
the full history each time. Only a compatible continuation mechanism lets
the client omit earlier context safely.

**Model work.** Preserve the longest semantically valid input prefix for KV
cache reuse. Keep rendering deterministic. A late instruction or new tool
definition may force an upfront field to change. Report the affected boundary
when known. Reject changes that would alter scope. A reused SDK object says
nothing about a cache hit on the server.

### First implementation and validation

Build one SDK adapter and one HTTP adapter. Compare incremental preparation
against a fresh render of the same ledger after append, fork, trim, and
rewrite. Verify byte serialization round trips and branch isolation.

Benchmark repeated short follow-ups against a fixed long document. Count
blocks converted and measure preparation time, SDK serialization, bytes sent,
and retained memory separately. Compare with rebuilding every turn. Record
provider-reported cached tokens when available. Use those measurements to
decide which native representations are worth keeping.
