# What to probe next on Basalt v0.12.0

[Deployment matrix](CAPABILITIES.md#local-basalt-deployments) · [Source excerpts](RESEARCH.md#basalt-model-selection) · [Placement results](evals/results/2026-12-31-hy41-flash-placement.md)

**First download — [Muse Glimmer 1.5 30B NVFP4](https://huggingface.co/jesdga/Muse-Glimmer-1.5-Basalt/tree/main)
(19.3 GB).** It changes two parts of the conversation that matter for the
ledger. Basalt keeps late text system turns in place, and the model
addresses separate messages to the user, itself, commentary or a tool.
The parser can merge commentary into visible text or reasoning depending
on the output format. Check which boundaries reach the client before
adding a new block type. See the [dialect](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/models/museglimmer.py#L363-L374).

**For prefix-preserving discovery, keep Hy4.1 for the next experiment.**
Basalt's [Responses adapter](RESEARCH.md#basalt-prompt-placement) collects
search hits before the model renderer runs. On Hy4.1 the function affected
the prefix and also appeared in the result. The [Messages adapter](https://github.com/jesdga95/basalt/blob/v0.12.0/serve/frontend.py#L816-L862)
instead expands deferred references within tool results. A future
`/v1/messages` transport could compare the same three priming cases
while requiring successful invocation. That route is untested here.

## Download priorities

Ranked by new evidence for this client. Sizes refer to the named download,
independent of runtime memory requirements. Only Hy4.1 was measured in
the placement experiments. The other rows are hypotheses from
[Basalt's model guides](RESEARCH.md#basalt-model-selection).

| Model | What it adds to the experiments | Priority |
| --- | --- | --- |
| Muse Glimmer 1.5 | Late system role, addressed updates, date-dependent prefix, structured answers after commentary | First |
| [Inkling 2 Mini](https://huggingface.co/jesdga/Inkling-2-Mini-Basalt/tree/main) | JSON calls, numeric effort and reasoning that can persist at `none`. Compare plain text against schema-constrained answers. | Second, 19.6 GB |
| [Qwen4-35B-A3B](https://huggingface.co/jesdga/Qwen4-35B-A3B-Basalt/tree/main) | Native token-aware parser, literal call syntax versus genuine calls, typed arguments and result ordering | Third, 34.4 GB NVFP4 |
| Mistral 5 Nano | Another late-system implementation. Test adjacent message grouping, forced calls and `none` mapping to low. | Alternative to Muse, 55.15 GiB |
| Gemma 4 | Distinct call syntax and binary thinking control. Test strings against typed JSON arguments. | Smaller parser comparison, 12B text pack 13.4 GiB |
| DeepSeek-V4.1-Flash | DSML calls, numerical effort and a reference encoder capable of later system tools. Basalt still supplies request-wide tools to its leading system turn. | Later, 260 GB IQ1_M |
| Qwen3.8-Flash-Next | Evaluate calls near the end of reasoning on v0.12.0. The earlier local run used v0.8.0. | Reuse the earlier pack if available |
| Qwen3.8-27B | Dense counterpart with similar exposed controls to Flash-Next | Secondary comparison |
| Qwen3.6-35B-A3B | Legacy compatibility with an opt-in build | Skip for new coverage |
| Hy4.1-flash | Existing baseline for placement tests across transports | Keep |
| Hy4-flash | Compare the older distinct `max` tier | Low |
| ERNIE-5.5-Flash | Additional XML call parser in a text-only preview | Low given the 166.72 GB pack |
| GLM-5.3-Flash | Distinct thinking-history control and limited published tool evidence | Later, requires conversion in this release |

## First run on Muse

Point a [named connection](CONNECTIONS.md) at Muse. Run the same command
on Hy4.1 with a different connection name to compare routes. The command
uses synthetic data, no application handlers and no ID-based storage.

```sh
uv run examples/probe.py --transport responses --env muse --temperature 0 --repeat 2 \
  --only late_system late_system_user_cache search_hoist_cache search_schema_copies \
  reasoning_effort response_schema assistant_call parallel_calls reversed_results \
  --markdown muse.md --json muse.json
```

1. Compare [visibility](evals/late_system.md) and [role equivalence](evals/responses/late_system_user_cache.md).
   A visible label plus two cross-role cache misses would be consistent
   with distinct rendering. Hy4.1 had hits in both directions.
2. Compare [search placement](evals/responses/search_hoist_cache.md) and
   [description cost](evals/responses/search_schema_copies.md). Prefix
   reuse depends on the serving implementation and model renderer.
3. Assess effort and ordinary calls with the existing controls. A
   `reasoning_effort` miss is plausible because Muse maps `none` to low.
   The current probes do not identify individual commentary recipients.
   A follow-up should request a progress update, one structured call and
   a final answer, then compare item order under text and JSON output.
