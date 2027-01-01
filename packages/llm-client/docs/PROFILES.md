# From a probe report to a client profile

A profile belongs to a **route**. Keep the model revision, serving engine,
template, transport and gateway version with the settings you adopt. Test a
direct connection and a gateway separately, even if both use the same model.

## Run a focused survey

From the package directory, choose a [connection](CONNECTIONS.md).
Preview the checks with `--list`. The second command sends real requests.

```sh
uv run examples/probe.py --tune --list
uv run examples/probe.py --tune --connection default --json survey.json --markdown survey.md
```

`--tune` runs two trials with fresh markers by default. It skips the cache
experiments and requests no server-side storage. No tool handlers run.
These counts include the text baseline and all controls.

| Transport and catalog | Focused probes | Maximum requests per route for two trials | Production profile |
| --- | ---: | ---: | --- |
| [`chat_completion`](evals/README.md#probe-catalog) | 14 | 78 | [`ChatCompletionProfile`](PROVIDERS.md#configurable-chat-profile) |
| [`responses`](evals/responses/README.md#probe-catalog) | 13 | 66 | [`ResponsesProfile`](PROVIDERS.md#responses) |
| [`messages`](evals/messages/README.md#probe-catalog) | 6 | 36 | [`MessagesProfile`](PROVIDERS.md#messages) |

Choose another transport with `--transport responses` or `--transport messages`.
Use `--connection direct default` to compare routes. Add `--bifrost default` for
Messages when `default` needs the gateway's Anthropic integration prefix.

For a narrower question, replace `--tune` with `--repeat 2 --only` and the
probe names. Use `--repeat 2` alone for the full catalog. The full Responses
survey includes [ID continuation](evals/responses/previous_response_id.md),
which requests storage of synthetic input.

## Review and copy

Read **Suggested profiles** in the Markdown report or the terminal. Each
route has its own settings and diagnostic notes. For example, a Chat route
that recalled labels from `reasoning` and failed client-side discovery
could produce this snippet.

```python
from llk_stack.llm_client.profiles.chat_completion import ChatCompletionProfile

profile = ChatCompletionProfile(
    instruction_policy="strict",
    reasoning_field="reasoning",
    tool_loading_policy="strict",
)
```

Pass `profile=profile` when constructing the [matching backend](PROVIDERS.md).
Keep credentials in the connection. The report never modifies your application.
For data-only reuse, `targets[route].profile` in the JSON report contains the
same constructor arguments. Check the transport, requested model and route
before copying them. A failed baseline produces `null`. Each finding includes
`strength` and `limit` alongside its verdict. `profile_notes` explains the choices.

## How settings are selected

The [selector](../src/llk_stack/llm_client/evals/recommend.py) considers
one route at a time. Every `text` trial must pass. One successful trial
yields defaults only. A feature needs at least two matching trials and
the same number of attempts as the baseline. Mixed results, missing
controls and errors leave that feature unconfirmed.

| Decision | Evidence required | Otherwise |
| --- | --- | --- |
| Chat reasoning replay | One input field passes for every selected history, covering plain text, an unused declaration or a tool exchange. Prefer `reasoning_content` if both work. | Keep `Thinking` in the ledger and omit it from requests. An output field alone cannot select a replay field. |
| Chat template switch | In a text-only survey with no working plain field, a matched on/off test can select `preserve_thinking` or `preserved_thinking` with `reasoning_content`. | Send no template override. The switches have only been tested on text. |
| Responses replay | `content_only` passes in every selected content history and improves on at least one matching default that repeatedly missed or was rejected. | Keep empty reasoning summaries. Always leave stored continuation off unless the application opts in. |
| Chat or Responses client expansion | [Visibility](evals/client_visibility.md), [call](evals/client_call.md), [argument types](evals/client_types.md) and [round trip](evals/client_result.md) all pass. | Keep tools eager. A readable description can coexist with a decoder that forbids the call. |
| Messages late definitions | [Late round trip](evals/messages/reference_late_result.md) completes search, a newly declared lookup and the exact final answer. | Reject late declarations. Check [predeclared visibility](evals/messages/reference_visibility.md) separately. |

For client expansion, choose the names to defer yourself. With a recommended
`tool_loading_policy="client"`, use `dataclasses.replace(profile, deferred_tools=frozenset({"stock"}))`.
Keep the search tool eager. Follow the [tool guide](TOOLS.md#client-side-tool-loading)
to answer it. A Messages profile with `late_tools="defer"` instead accepts a new
definition and `ToolReferenceResult` after search.

If you already know the catalog at the start of a Messages session, check
[visibility](evals/messages/reference_visibility.md),
[selection](evals/messages/reference_selection.md) and the
[predeclared round trip](evals/messages/reference_result.md) together.
The report recommends choosing names with `deferred_tools` only when all
three pass repeatedly. The setting applies separately from `late_tools`.

## Where judgment still matters

- A [strength](evals/README.md#probe-catalog) describes the scope of a pass.
  A missed answer can reflect formatting or sampling. Check the failed step
  and its controls before blaming a particular layer.
- A role label can survive conversion to ordinary text. Chat therefore keeps
  strict instructions. Cache counters never select a tool policy. Storage,
  reasoning effort, budgets and handler permissions remain application choices.
- A targeted run covers only its selected histories. Replay and discovery are
  tested separately. Verify their combination on your own representative turns,
  especially after changing versions or sampling settings. A profile configures
  encoding and validation. Check [ledger compatibility](PROVIDERS.md#checking-compatibility)
  and generation readiness separately.
