# Tool calling · API proposal

[Client design](DESIGN.md) · [Tool definitions across providers](TOOL_DEFINITIONS.md) · [Research appendix](RESEARCH.md)

**Definitions belong to the conversation. Bindings belong to the application.**
A caller can change who fulfills a tool call without changing the model's
context or invalidating the cached prefix.

## Declare once, bind selectively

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
