# Rerun Qwen3.8-Flash-Next Chat Completions on Basalt v0.12.0

**Status** · Backlog · Requires the Bifrost deployment machine

Replace the stale [instruction and reasoning observations](../RESEARCH.md#local-observations)
and [manual inventory call](../RESEARCH.md#local-qwen-manual-tool-call).
The later [Messages and Responses runs](../RESEARCH.md#qwen38-flash-next-on-basalt-v0120)
cover different transports.

Verify Basalt v0.12.0 and record the Bifrost version. Configure
[connections/qfn-bifrost.json](../CONNECTIONS.md) for Qwen3.8-Flash-Next.
From the package directory run

```sh
uv run examples/probe.py --connection qfn-bifrost --temperature 0 --repeat 2 \
  --only initial_system initial_developer replay_text_reasoning replay_text_reasoning_content tool_call tool_result \
  --json qwen-chat.json --markdown qwen-chat.md
LLM_CONNECTION=qfn-bifrost uv run examples/tool_calling.py
```

- Check marker recall for both instruction roles and reasoning fields.
  Repeat the same history without prior reasoning for a matched prompt-token
  control. Record input counts separately from recall.
- Verify the manual call requests SKU A-100, the result uses the matching
  call ID and the answer reports 12 units. Record finish reason and response
  field names without raw reasoning or credentials.
- Save the reviewed report under `docs/evals/results/`. Update
  [research](../RESEARCH.md) and [capabilities](../CAPABILITIES.md) with
  the date, versions, seed, settings and observed outcomes.
