# Example connections

From the package directory, copy [.env.example](../.env.example) to
`.env` or `.env.<name>`. Fill in the endpoint, model ID and API key in
each file. Pick a name for each route and model combination you use.

| Example command | Connection file |
| --- | --- |
| `uv run examples/local.py` | `.env` |
| `LLM_ENV=direct uv run examples/local.py` | `.env.direct` |
| `LLM_ENV=qfn-bifrost uv run examples/tool_calling_auto.py` | `.env.qfn-bifrost` |

In VS Code, start any example and enter the connection name when prompted.
Accept `default` for `.env`. Names may contain letters, digits, underscores
and hyphens. The name `example` is reserved for the template.

Each example reads one complete file. Values are literal and do not inherit
from another file or from shell credentials. A missing file or blank field
stops the example before it sends a request. Git ignores local connection
files and tracks the placeholder template.

The selector changes the connection only. These examples use the
`Qwen38FlashNext` profile. The [Hy4.1-Flash tests](RESEARCH.md#direct-basalt-tests)
used direct HTTP probes. An environment name does not select a model profile.
