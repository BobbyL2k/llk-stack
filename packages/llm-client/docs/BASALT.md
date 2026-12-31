# What to probe next on Basalt v0.12.0

> Cache measurements before 2026-12-31 14:10 UTC are invalid. See the [replacement runs](RESEARCH.md#kv-cache-revalidation).

[Deployment matrix](CAPABILITIES.md#local-basalt-deployments) · [Source excerpts](RESEARCH.md#basalt-model-selection) · [Placement results](evals/results/2026-12-31-hy41-flash-placement.md)

**Local models.** The [model inventories](RESEARCH.md#local-messages-deployment)
include Hy4.1-Flash, Qwen3.8-Flash-Next and Muse-Glimmer-1.5. Basalt
switches the active model on request. Complete both the direct and
gateway runs for one model before starting the next.

[Muse Glimmer 1.5 30B NVFP4](https://huggingface.co/jesdga/Muse-Glimmer-1.5-Basalt/tree/main)
(19.3 GB) adds two cases that matter for the ledger. Its Basalt
dialect keeps late text system turns in place, and the model
addresses separate messages to the user, itself, commentary or a tool.
The parser can merge commentary into visible text or reasoning depending
on the output format. Check which boundaries reach the client before
adding a new block type. See the [dialect](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/models/museglimmer.py#L363-L374).

**For deferred tool discovery on Hy4.1, use direct Messages.** The
[Responses adapter](RESEARCH.md#basalt-prompt-placement) collects
search hits before the model renderer runs. The [Messages adapter](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/frontend.py#L816-L862)
expands deferred references within tool results. The [Messages comparison](evals/results/2026-12-31-hy41-flash-messages.md)
checks actual search calls, description length and which initial tool list
matches the loaded prefix. Direct Basalt reported reads for 94.4–94.6%
of loading-turn input. Through Bifrost the model saw the deferred
description early. Withholding the definition until after search
produced a correct call with zero reads. A [fixed dispatcher](evals/messages/dispatch_cache.md)
reused 93.8% through Bifrost while keeping the declared tools stable.

## Download priorities

Sizes refer to the named download, independent of runtime memory
requirements. Potential experiments come from
[Basalt's model guides](RESEARCH.md#basalt-model-selection). The
[deployment matrix](CAPABILITIES.md#local-basalt-deployments) separates
measured results from those expectations.

| Model | What it adds to the experiments | Priority |
| --- | --- | --- |
| Muse Glimmer 1.5 | Late system role, addressed updates, date-dependent prefix, structured answers after commentary | Available |
| [Inkling 2 Mini](https://huggingface.co/jesdga/Inkling-2-Mini-Basalt/tree/main) | JSON calls, numeric effort and reasoning that can persist at `none`. Compare plain text against schema-constrained answers. | Next, 19.6 GB |
| [Qwen4-35B-A3B](https://huggingface.co/jesdga/Qwen4-35B-A3B-Basalt/tree/main) | Native token-aware parser, literal call syntax versus genuine calls, typed arguments and result ordering | Then, 34.4 GB NVFP4 |
| Mistral 5 Nano | Another late-system implementation. Test adjacent message grouping, forced calls and `none` mapping to low. | Alternative to Muse, 55.15 GiB |
| Gemma 4 | Distinct call syntax and binary thinking control. Test strings against typed JSON arguments. | Smaller parser comparison, 12B text pack 13.4 GiB |
| DeepSeek-V4.1-Flash | DSML calls, numerical effort and a reference encoder capable of later system tools. Basalt still supplies request-wide tools to its leading system turn. | Later, 260 GB IQ1_M |
| Qwen3.8-Flash-Next | Evaluate calls near the end of reasoning on v0.12.0. The earlier local run used v0.8.0. | Available |
| Qwen3.8-27B | Dense counterpart with similar exposed controls to Flash-Next | Secondary comparison |
| Qwen3.6-35B-A3B | Legacy compatibility with an opt-in build | Skip for new coverage |
| Hy4.1-flash | Existing baseline for placement tests across transports | Keep |
| Hy4-flash | Compare the older distinct `max` tier | Low |
| ERNIE-5.5-Flash | Additional XML call parser in a text-only preview | Low given the 166.72 GB pack |
| GLM-5.3-Flash | Distinct thinking-history control and limited published tool evidence | Later, requires conversion in this release |

## Comparing Muse with Hy4.1

Use the same [named connections](CONNECTIONS.md) and change only the
model ID. The command uses synthetic data, no application handlers
and no ID-based storage.

```sh
uv run examples/probe.py --transport responses --model Muse-Glimmer-1.5 \
  --env direct default --temperature 0 --repeat 2 --timeout 600 \
  --only late_system late_system_user_cache search_cache search_hoist_cache search_schema_copies \
  reasoning_effort response_schema assistant_call parallel_calls reversed_results \
  --markdown muse.md --json muse.json
```

The [Muse results](evals/results/2026-12-31-muse-glimmer-15-responses.md)
show why the [role comparison](evals/responses/late_system_user_cache.md)
matters. When the controls passed, changing the late role lost reuse in
both directions. [Qwen](evals/results/2026-12-31-qwen38-flash-next-responses.md)
and [Hy4.1](evals/results/2026-12-31-hy41-flash-placement.md) reused
nearly the full prompt under the same swaps. None of these observations
establishes instruction precedence.

Muse used the discovered function on both routes without a cache hit.
The [description-cost test](evals/responses/search_schema_copies.md)
failed a prerequisite, so the number of copies remains unknown.
The requested `none` effort still returned thinking. The tests verify
mixed text and call history, parallel calls and reversed results.
They do not distinguish individual commentary recipients.
