# Compare existing LLM endpoint compatibility tools

**Status** · Backlog

Before expanding the [probe suite](../evals/README.md), identify which
existing tests or methods we can reuse and which gaps still require our own
probes. Check whether any project turns measured behavior into a usable
[client profile](../PROFILES.md) for a specific model, engine and gateway.

## Starting points

| Source | What to investigate |
| --- | --- |
| [LLM-API-Spec](https://github.com/ManojBableshwar/LLM-API-Spec) | Black-box capability checks across API schemas |
| [llm-comply](https://github.com/Oaklight/llm-comply) | Behavioral checks across Chat Completions, Responses, Messages and Google GenAI |
| [isloss paper](https://arxiv.org/abs/2611.15543) | Detecting silent changes to roles, tools and replies during translation, including Bifrost |
| [openai-compatible-tester](https://github.com/avelrl/openai-compatible-tester) | Multi-turn history and tool call tests for agent clients |
| [llm-api-benchmark](https://github.com/Moloch-AI/llm-api-benchmark) | Detecting accepted parameters that have no observable effect |
| [llmprobe](https://github.com/FactusConsulting/llmprobe) | Capability discovery and machine-readable reports |

## Questions to answer

- Which checks work with endpoint access alone? Which require access to
  translated requests, gateway internals or a reference endpoint?
- How do they distinguish field visibility, successful invocation and a
  complete tool round trip? How do they handle failed controls and mixed trials?
- Do they test reasoning replay across text and tool turns, late tool
  definitions, schema placement and KV cache retention independently?
- Can findings drive client settings? Which choices still need operator judgment?

## Deliverable

Produce a comparison table against our three transport catalogs. Recommend
what to reuse, adapt or build, with licensing constraints where relevant.
Record versions, retrieval dates and supporting excerpts in the
[research appendix](../RESEARCH.md). Distinguish documented claims from
behavior verified independently.
