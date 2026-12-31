# Tool calling

[Client design](DESIGN.md) · [Tool definitions across providers](TOOL_DEFINITIONS.md) · [Research appendix](RESEARCH.md)

**Definitions belong to the conversation. Bindings belong to the application.**
A caller can change who fulfills a tool call without changing the model's
context or invalidating the cached prefix.

## Manual invocation with Qwen3.8-Flash-Next

Run `uv run examples/tool_calling.py` from the package directory with
a [local connection](CONNECTIONS.md) configured. The [example](../examples/tool_calling.py) calls a local
inventory function. In manual mode the caller executes every handler.

Import `ToolDefinition`, `ToolCall`, `ToolResult` and `ToolReferenceResult` from
`llk_stack.llm_client.tools`. Their shared union is `ToolBlocks`. Append
definitions before the first user turn. Each generation returns ordered
blocks and a `result.calls` tuple. The session has already recorded those
calls, so only append their results.

```python
session.append(stock_definition, Text("user", "Check stock for SKU A-100."))
result = await session.generate()
for call in result.calls:
    args = call.arguments
    if call.name != "stock" or args != {"sku": "A-100"}:
        raise ValueError("Unexpected tool request")
    count = stock(args["sku"])
    session.append(ToolResult(call_id=call.id, content=str(count)))

if result.calls:
    result = await session.generate()
```

The profile checks names, IDs, JSON object shape, and call/result order.
The caller must validate arguments against the schema and authorize each
operation. The optional output schema stays in the ledger. Qwen receives
only the input schema. Tool results carry text, including JSON encoded as
text when appropriate.

Use `session.pending_calls` to inspect unanswered requests. Results may
arrive in any order. Generation stays blocked until every ID has a result.
To restore across processes, import `TOOL_BLOCKS` from the same module and
use `Ledger.from_bytes(data, extensions=TOOL_BLOCKS)` before binding the ledger.

## Responses function calls

The [Responses transport](PROVIDERS.md#responses) uses the same
`ToolDefinition`, `ToolCall`, `ToolResult` and `ToolSet` APIs. A function
definition normally goes in the top-level `tools` array. Each call is an
ordered output item. `call.id` holds its wire `call_id`, which the client
copies into `function_call_output`. The output item's own `id` can differ.
The optional output schema remains local.

To keep a specific definition at its position in `input`, use
`ResponsesProfile(inline_tools=frozenset({"price"}))`. This sends an
`additional_tools` developer item. To request deferred loading of an
upfront function, put its name in `deferred_tools`. These are requests
to the route. On [Basalt v0.12.0](CAPABILITIES.md#responses), a first
late function worked, but mixing it with an existing upfront function
failed both trials. For that deployment, declare known functions upfront.

## Client-side tool loading

`ChatCompletionProfile`, `Qwen38FlashNext` and `ResponsesProfile` support
the same opt-in conversion. The [probe CLI](PROFILES.md) can recommend it.
Keep the search function eager. Select the names to hide on the profile.

```python
from llk_stack.llm_client.profiles.qwen import Qwen38FlashNext
from llk_stack.llm_client.profiles.responses import ResponsesProfile
from llk_stack.llm_client.tools import ToolReferenceResult

hidden = frozenset({"stock"})
chat = Qwen38FlashNext(tool_loading_policy="client", deferred_tools=hidden)
responses = ResponsesProfile(tool_loading_policy="client", deferred_tools=hidden)

# In a session created with either profile, after validating the search call
session.append(stock_definition, ToolReferenceResult(search_call.id, ("stock",)))
```

If you already appended the definition, append just the reference. The
client keeps selected definitions out of top-level `tools` on every turn.
It encodes the referenced functions in order as a JSON array of
`name`, `description` and `parameters` objects. Chat sends the array as
tool message text and Responses sends it as `function_call_output.output`.
Unreferenced hidden definitions and all output schemas stay local. The ledger retains the original blocks.
Restore with the same profile settings or check compatibility with a new one.

A reference must answer a pending call and name previously declared hidden
tools. Production profiles reject calls to hidden tools until referenced.
Binding and authorization remain separate. Servers that constrain calls to
top-level names can still read the schema and then repeat search. Test
[visibility](evals/client_visibility.md), [invocation](evals/client_call.md),
[argument types](evals/client_types.md), [round trip](evals/client_result.md),
[read cache](evals/client_visibility_cache.md)
and [call cache](evals/client_cache.md) separately. The
[Basalt tests](evals/results/2026-12-31-client-discovery.md) verified
cached reads but no successful invocation with this conversion.

## Messages tool references

Use [Messages](PROVIDERS.md#messages) when the route supports deferred
tools by reference. The [working example](../examples/local_messages.py)
uses an eager search function and a deferred inventory function.

```python
from llk_stack.llm_client.profiles.messages import MessagesProfile
from llk_stack.llm_client.tools import ToolReferenceResult, ToolSet

profile = MessagesProfile(deferred_tools=frozenset({"stock"}))
# Create the Messages client with this profile. After verifying the search call,
# resolve it manually and bind only the inventory lookup.
session.append(ToolReferenceResult(search_call.id, ("stock",)))
run = await session.run(ToolSet({"stock": lookup_stock}), max_steps=2)
```

The lookup definition must precede its reference in the ledger. If its
name is unknown until search returns, choose `MessagesProfile(late_tools="defer")`
and append the new definition alongside that result. Only the names
appear in the reference. The matching definitions
remain in `tools` on replay. A reference answers a pending call just like
a text result. Neither a definition nor a reference installs a handler.

Test [selective exposure](evals/messages/reference_selection.md) and
[prefix reuse](evals/messages/reference_cache.md) on the actual route.
See the [Hy4.1 comparison](evals/results/2026-12-31-hy41-flash-messages.md).

## Automatic invocation

Run `uv run examples/tool_calling_auto.py` to have the session invoke the
inventory lookup and continue to the answer. Import `ToolSet` and
`ToolExecutionError` from `llk_stack.llm_client.tools`. A handler receives
one dictionary of arguments and returns text directly or asynchronously.
Encode structured results as JSON text. The optional output schema is
metadata only.

### Declare once, bind selectively

Each tool has its own `ToolDefinition` ledger block with a name, description,
input schema, and optional output schema. The provider prepares the active definitions in
declaration order. A profile that requires upfront definitions can render
them in a separate request field and reject late declarations. An inline
profile can preserve their position. Binding a handler never adds a definition.

```python
session.append(stock_definition, price_definition)
session.append(Text("user", "Can I buy two of A, and at what price?"))


# Both tools are visible. Only the stock lookup may run automatically.
def lookup_stock(args: dict) -> str:
    return str(stock(args["sku"]))


bindings = ToolSet({stock_definition.name: lookup_stock})
run = await session.run(bindings, max_steps=8)

if run.pending_calls:
    for call in run.pending_calls:
        print(call.id, call.name, call.arguments)
    # The application can return control to a person or another service here.
```

Bindings are scoped to the run. They can be reused across sessions and are
never serialized. Before dispatch the library checks the tool name and
validates arguments against the ledger definition using JSON Schema
Draft 2020-12 with remote retrieval disabled. Bind only trusted definitions
and enforce application permissions inside the handler. A missing handler
means manual work.

## Search results and portability

An ordinary tool result carries data. Registering schemas requires explicit
search semantics. [OpenAI Responses](RESEARCH.md#openai) and
[DeepSeek Flash Responses](RESEARCH.md#deepseek) have dedicated search output
items. [Hy4.1-flash](RESEARCH.md#tencent-hy41-flash) nests search output inside
a tool message. The [Responses search probe](evals/responses/search_result.md)
exercises the whole exchange using synthetic data. A future shared
search-result block could carry the search call ID and ordered definitions.
Keep each wire format in its adapter.
Reserve [profile extensions](PROVIDERS.md#typed-block-extensions) for behavior
the shared abstraction cannot express. No returned schema binds a handler.

## One turn or a loop

- `await session.generate()` always makes one model call. It commits the
  ordered output, including any `ToolCall` blocks. Inspect `result.calls`
  and append a `ToolResult` for each ID to handle everything manually.
- `await session.run(bindings, max_steps=8)` first resolves outstanding calls,
  then generates as needed. It stops on a final answer, manual work, a
  failure, or the model-call limit. The result exposes the stop reason,
  pending calls, and the generations made during this run. `run.steps`
  counts model generations toward `max_steps`. Tool executions cost no
  steps. Each call to `session.run()` starts at zero.

## Hybrid invocation with one step budget

Run `uv run examples/tool_calling_hybrid.py --max-steps 4` to try the
[hybrid example](../examples/tool_calling_hybrid.py). The caller binds stock
and supplies a synthetic price manually. One generation can request both
tools. With `--max-steps 1` the caller can still record both results, but
there is no budget left to generate a final answer.

```text
Model         ToolCall #1 price(A)       manual
Model         ToolCall #2 stock(A)       bound
Application   ToolResult #2 "12"         recorded automatically
              pause with #1 pending
Caller        ToolResult #1 "$5"         supplied manually
Model         "Yes. Two cost $10."
```

```python
remaining = 4
while remaining > 0:
    run = await session.run(bindings, max_steps=remaining)
    remaining -= run.steps
    if run.stop_reason != "manual":
        break
    for call in run.pending_calls:
        if call.name != "price" or call.arguments != {"sku": "A"}:
            raise ValueError("Unexpected price request")
        session.append(ToolResult(call.id, "$5"))
```

If manual work spans requests, save `remaining` alongside the ledger.
The budget belongs to the caller and resets only when the caller chooses.

Match results by call ID, never by tool name or position. Record completion
order in the ledger. An adapter can render results in request order if needed.
Block generation until every call is resolved. Reject duplicate and unknown
result IDs. Restoring a snapshot with result #2 must leave only #1 pending.

The loop runs handlers sequentially and appends each success immediately.
Synchronous handlers run on the event loop. Use async handlers for I/O.

| `run.stop_reason` | Meaning |
| --- | --- |
| `complete` | The last generation requested no tools. Inspect `run.generations[-1].finish_reason` for the provider's stop reason. |
| `manual` | Unbound calls remain. A run that starts with pending work may have zero generations. |
| `limit` | The last permitted generation requested tools. Bound results are recorded. Call `run` again to continue. |

Validation or handler failure raises `ToolExecutionError`. Its `call` is
still pending and the original exception is available as `__cause__`.
Check for side effects before resuming. A new run with the same binding
will retry the pending call. Append a reconciled result manually to skip
that retry. Cancellation also leaves unfinished calls pending.
