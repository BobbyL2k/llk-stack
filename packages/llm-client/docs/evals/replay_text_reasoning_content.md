# Recall reasoning_content from a text turn

[`replay_text_reasoning_content`](README.md) · [Shared verdict rules](README.md#reading-the-results)

Can the model recover a synthetic code carried only by `assistant.reasoning_content`
after a completed assistant text turn without tools?

## Method

Send no tool declarations. Ask the assistant to assign a warehouse code. Test a
neutral assignment confirmation with no code, then a visible code in the assistant
reply. Finally place a fresh code in a Thinking block encoded as
`reasoning_content`, alongside the neutral confirmation. Ask for the assigned code
alone.

## Decision

Require `UNKNOWN` for the absent code and an exact copy of the visible code in the
controls. The target must return only the new code. An incorrect control is
inconclusive. A response containing the code only in reasoning fails.

Compare [the unused-tool case](replay_declared_reasoning_content.md) and [replay
during a tool call](replay_tool_reasoning_content.md). Visibility cannot identify
which layer retained or removed the field.
