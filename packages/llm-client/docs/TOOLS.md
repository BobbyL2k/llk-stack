# Tool calling

[Client design](DESIGN.md) · [Tool definitions across providers](TOOL_DEFINITIONS.md) · [Research appendix](RESEARCH.md)

**Definitions belong to the conversation. Bindings belong to the application.**
A caller can change who fulfills a tool call without changing the model's
context or invalidating the cached prefix.

## Manual invocation with Qwen3.8-Flash-Next

Run `uv run examples/tool_calling.py` from the package directory with
`.env` configured. The [example](../examples/tool_calling.py) calls a local
inventory function. The client never executes a handler.

Import `ToolDefinition`, `ToolCall`, and `ToolResult` from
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

## Proposed automatic invocation

The remaining examples describe a future API. `ToolSet` and `session.run`
are not implemented.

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
bindings = ToolSet({stock_definition.name: lookup_stock})
run = await session.run(bindings, max_steps=8)

if run.pending_calls:
    for call in run.pending_calls:
        print(call.id, call.name, call.arguments)
    # The application can return control to a person or another service here.
```

Bindings are scoped to the run. They can be reused across sessions and are
never serialized. Validate each requested name and its arguments against
the active definition before dispatch. A missing handler means manual work.
An undeclared name or invalid arguments must never trigger a handler.

## Search results and portability

An ordinary tool result carries data. Registering schemas requires explicit
search semantics. [OpenAI Responses](RESEARCH.md#openai) and
[DeepSeek Flash Responses](RESEARCH.md#deepseek) have dedicated search output
items. [Hy4.1-flash](RESEARCH.md#tencent-hy41-flash) nests search output inside
a tool message. A future shared search-result block could carry the search
call ID and ordered definitions. Keep each wire format in its adapter.
Reserve [profile extensions](PROVIDERS.md#typed-block-extensions) for behavior
the shared abstraction cannot express. No returned schema binds a handler.

## One turn or a loop

- `await session.generate()` always makes one model call. It commits the
  ordered output, including any `ToolCall` blocks. Inspect `result.calls`
  and append a `ToolResult` for each ID to handle everything manually.
- `await session.run(bindings, max_steps=8)` first resolves outstanding calls,
  then generates as needed. It stops on a final answer, manual work, a
  failure, or the model-call limit. The result exposes the stop reason,
  pending calls, and the generations made during this run.

## A mixed turn

```text
Model         ToolCall #1 price(A)       manual
Model         ToolCall #2 stock(A)       bound
Application   ToolResult #2 "12"         recorded automatically
              pause with #1 pending
Caller        ToolResult #1 "$5"         supplied manually
Model         "Yes. Two cost $10."
```

```python
# After the caller obtains the price for the outstanding call
(price_call,) = run.pending_calls
session.append(ToolResult(call_id=price_call.id, content="$5"))
run = await session.run(bindings, max_steps=8)
```

Match results by call ID, never by tool name or position. Record completion
order in the ledger. An adapter can render results in request order if needed.
Block generation until every call is resolved. Reject duplicate and unknown
result IDs. Restoring a snapshot with result #2 must leave only #1 pending.

Start with sequential dispatch of independent bound calls. Record each
success immediately. If a handler fails after a possible side effect, pause
for caller reconciliation before retrying. A ledger alone cannot guarantee
exactly-once execution across a crash.
