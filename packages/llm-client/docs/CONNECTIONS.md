# Example connections

From the package directory, copy [.env.example](../.env.example) to
`.env` or `.env.<name>`. Fill in the endpoint, model ID and API key in
each file. Pick a name for each route and model combination you use.

| Example command | Connection file |
| --- | --- |
| `uv run examples/local.py` | `.env` |
| `LLM_ENV=direct uv run examples/local.py` | `.env.direct` |
| `LLM_ENV=direct uv run examples/local_responses.py` | `.env.direct` |
| `LLM_ENV=direct uv run examples/local_messages.py` | `.env.direct` |
| `uv run examples/local_messages.py --bifrost` | `.env` |
| `LLM_ENV=qfn-bifrost uv run examples/tool_calling_auto.py` | `.env.qfn-bifrost` |

In VS Code, start any example and enter the connection name when prompted.
Use `default` for `.env`. The Messages discovery example suggests `direct`
for the verified native route. Names may contain letters, digits, underscores
and hyphens. The name `example` is reserved for the template.

Each example reads one complete file. Values are literal and do not inherit
from another file or from shell credentials. A missing file or blank field
stops the example before it sends a request. Git ignores local connection
files and tracks the placeholder template.

The selector changes the connection only. The Chat Completions examples use
`Qwen38FlashNext`. [local_responses.py](../examples/local_responses.py)
uses [Responses](PROVIDERS.md#responses) with stateless replay.
[local_messages.py](../examples/local_messages.py) uses [Messages](PROVIDERS.md#messages)
for a manual discovery call followed by an automatically bound stock lookup.
Use a route with verified deferred loading. On a gateway that exposes stock
early the example can stop at the discovery guard.

The [capability probes](evals/README.md) use a separate probe profile per transport.
Run `uv run examples/probe.py --tune --env default direct` for a paired
comparison with [copyable profile settings](PROFILES.md) for each route.
For the [Responses suite](evals/responses/README.md), run
`uv run examples/probe.py --transport responses --env default direct`.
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
uv run examples/probe.py --transport messages --env direct default --bifrost default --only reference_cache reference_late_cache reference_continuation_cache
uv run examples/probe.py --transport messages --env direct --model Qwen3.8-Flash-Next --timeout 600
```

`--model` selects one model for all connections in that invocation.
It leaves the files unchanged. On an engine that loads models on demand,
finish all transports and routes for one model before starting the next.
Use `--timeout` in seconds to allow a cold load. Check that the selected
connections expose the requested ID.
