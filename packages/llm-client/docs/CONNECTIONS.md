# Example connections

Copy [connections/example.json](../connections/example.json) to
`connections/default.json` or `connections/<name>.json`. Set `BASE_URL`,
`MODEL_ID` and `API_KEY` for each connection. Git ignores local connections.

| Example command | Connection file |
| --- | --- |
| `uv run examples/local.py` | `connections/default.json` |
| `LLM_CONNECTION=direct uv run examples/local.py` | `connections/direct.json` |
| `LLM_CONNECTION=direct uv run examples/local_responses.py` | `connections/direct.json` |
| `LLM_CONNECTION=direct uv run examples/local_messages.py` | `connections/direct.json` |
| `uv run examples/local_messages.py --bifrost` | `connections/default.json` |
| `LLM_CONNECTION=qfn-bifrost uv run examples/tool_calling_auto.py` | `connections/qfn-bifrost.json` |

In VS Code, start any example and enter the connection name when prompted.
Use `default` for `connections/default.json`. The Messages discovery example suggests `direct`
for the verified native route. Names may contain letters, digits, underscores
and hyphens. The name `example` is reserved for the template.

The selector changes the connection only. The Chat Completions examples use
`Qwen38FlashNext`. [local_responses.py](../examples/local_responses.py)
uses [Responses](PROVIDERS.md#responses) with stateless replay.
[local_messages.py](../examples/local_messages.py) uses [Messages](PROVIDERS.md#messages)
for a manual discovery call followed by an automatically bound stock lookup.
Use a route with verified deferred loading. On a gateway that exposes stock
early the example can stop at the discovery guard.

The [capability probes](evals/README.md) use a separate probe profile per transport.
Run `uv run examples/probe.py --tune --connection default direct` for a paired
comparison with [copyable profile settings](PROFILES.md) for each route.
For the [Responses suite](evals/responses/README.md), run
`uv run examples/probe.py --transport responses --connection default direct`.
The debugger prompts for the transport and one connection. Select
`direct` for native Messages. Use the CLI with `--bifrost` below for a
gateway connection whose configured URL needs the integration prefix.
The [Hy4.1-Flash comparison](RESEARCH.md#hy41-flash-behavioral-probes)
used `--temperature 0 --repeat 2 --max-tokens 2048` to allow room for
reasoning before the visible answer.

## Messages and model switching

Direct Basalt accepts `/v1/messages`. Bifrost's Anthropic integration
accepts `/anthropic/v1/messages`. For the [Messages probes](evals/messages/README.md)
pass the names of the Bifrost connections after `--bifrost`. A configured
base ending in `/anthropic` or `/anthropic/v1` works without that flag.
The CLI never retries a request against another route.

```sh
uv run examples/probe.py --transport messages --connection direct default --bifrost default --only reference_cache reference_late_cache reference_continuation_cache
uv run examples/probe.py --transport messages --connection direct --model Qwen3.8-Flash-Next --timeout 600
```

`--model` selects one model for all connections in that invocation.
It leaves the files unchanged. On an engine that loads models on demand,
finish all transports and routes for one model before starting the next.
Use `--timeout` in seconds to allow a cold load. Check that the selected
connections expose the requested ID.
