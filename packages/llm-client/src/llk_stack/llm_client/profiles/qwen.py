import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from ..core import Block, Instruction, Text, Thinking
from ..tools import TOOL_BLOCKS, ToolBlocks, ToolCall, ToolDefinition, ToolResult
from .base import ChatProfile, ChatState


@dataclass(frozen=True)
class Qwen38FlashNext(ChatProfile[ToolBlocks]):
    """Qwen3.8-Flash-Next on servers accepting chat_template_kwargs.

    Unsupported instructions are rejected by default. "client" lowers them
    to user messages in place. "api" delegates role handling to the server.
    """

    enable_thinking: bool = True
    preserve_thinking: bool = True
    reasoning_effort: Literal["low", "medium", "xhigh"] | None = None

    instruction_policy: Literal["strict", "client", "api"] = "strict"

    def __post_init__(self):
        if self.instruction_policy not in ("strict", "client", "api"):
            raise ValueError("Expected strict, client, or api instruction policy")
        if not isinstance(self.enable_thinking, bool) or not isinstance(
            self.preserve_thinking, bool
        ):
            raise TypeError("Thinking flags must be booleans")
        if self.reasoning_effort not in (None, "low", "medium", "xhigh"):
            raise ValueError("Expected low, medium, or xhigh reasoning effort")
        if not self.enable_thinking and self.reasoning_effort is not None:
            raise ValueError("Reasoning effort requires thinking to be enabled")

    @property
    def block_types(self) -> tuple[type[Block | ToolBlocks], ...]:
        return (Instruction, Text, Thinking, *TOOL_BLOCKS)

    def upfront_tool(self, block: Block | ToolBlocks) -> dict | None:
        if isinstance(block, ToolDefinition):
            return {
                "type": "function",
                "function": {
                    "name": block.name,
                    "description": block.description,
                    "parameters": block.input_schema,
                },
            }
        return None

    def options(self) -> dict[str, object]:
        options: dict[str, object] = {
            "chat_template_kwargs": {
                "enable_thinking": self.enable_thinking,
                "preserve_thinking": self.preserve_thinking,
            }
        }
        if self.reasoning_effort is not None:
            options["reasoning_effort"] = self.reasoning_effort
        return options

    def decode(self, message: dict) -> tuple[Block | ToolBlocks, ...]:
        blocks: list[Block | ToolBlocks] = []
        thinking = message.get("reasoning_content") or message.get("reasoning")
        if thinking:
            blocks.append(Thinking(thinking))
        if message["content"]:
            blocks.append(Text("model", message["content"]))
        for call in message.get("tool_calls") or ():
            if call["type"] != "function":
                raise ValueError("Expected a function call")
            function = call["function"]
            args = function["arguments"]
            if isinstance(args, str):
                args = json.loads(args)
            blocks.append(ToolCall(call["id"], function["name"], args))
        return tuple(blocks)

    def joins(self, previous: Block | ToolBlocks, block: Block | ToolBlocks) -> bool:
        if isinstance(previous, Thinking):
            return isinstance(block, ToolCall) or _model_text(block)
        return isinstance(block, ToolCall) and (
            isinstance(previous, ToolCall) or _model_text(previous)
        )

    def validate_append(
        self, state: ChatState[ToolBlocks], blocks: Sequence[Block | ToolBlocks]
    ) -> None:
        previous = state.trailing
        first = not state.messages
        definitions_open = not state.messages or (
            len(state.messages) == 1
            and isinstance(previous, Instruction)
            and previous.source == "system"
        )
        names = set()
        ids = set()
        pending = state.pending.copy()
        for block in blocks:
            if isinstance(previous, Thinking) and not self.joins(previous, block):
                raise ValueError(
                    "A Qwen Thinking block must be followed by model text or a tool call."
                )
            if (
                pending
                and not isinstance(block, ToolResult)
                and not (isinstance(previous, ToolCall) and isinstance(block, ToolCall))
            ):
                raise ValueError("Resolve pending tool calls before continuing")
            if isinstance(block, ToolDefinition):
                if not definitions_open:
                    raise ValueError("Qwen requires upfront tool definitions")
                if block.name in names or block.name in state.tools:
                    raise ValueError(f"Duplicate tool definition: {block.name}")
                names.add(block.name)
                continue
            if isinstance(block, ToolCall):
                if block.name not in names and block.name not in state.tools:
                    raise ValueError(f"Undeclared tool: {block.name}")
                if block.id in ids or block.id in state.call_ids:
                    raise ValueError(f"Duplicate tool call ID: {block.id}")
                ids.add(block.id)
                pending.add(block.id)
            elif isinstance(block, ToolResult):
                if block.call_id not in pending:
                    raise ValueError(
                        f"Unknown or resolved tool call ID: {block.call_id}"
                    )
                pending.remove(block.call_id)
            elif (
                self.instruction_policy == "strict"
                and isinstance(block, Instruction)
                and _unsupported(block, first)
            ):
                raise ValueError(
                    f"Unsupported Qwen {block.source} instruction. Only a single "
                    "initial system instruction is allowed in strict mode."
                )
            definitions_open = (
                first and isinstance(block, Instruction) and block.source == "system"
            )
            first = False
            previous = block

    def validate_generation(self, state: ChatState[ToolBlocks]) -> None:
        if state.pending:
            raise ValueError("Resolve pending tool calls before generating")
        if not state.messages:
            raise ValueError("Cannot generate from tool definitions alone")
        if state.trailing is not None and state.trailing.kind == Thinking.kind:
            raise ValueError(
                "Incomplete Qwen turn. Append model text or a tool call "
                "after the Thinking block, or trim it before generating."
            )

    def encode_group(self, group: Sequence[Block | ToolBlocks], *, first: bool) -> dict:
        head = group[0]
        if isinstance(head, ToolResult):
            return {
                "role": "tool",
                "tool_call_id": head.call_id,
                "content": head.content,
            }
        if isinstance(head, Instruction):
            message = self.encode(head)
            if self.instruction_policy == "client" and _unsupported(head, first):
                message["role"] = "user"
            return message
        if isinstance(head, Text) and head.source == "user":
            return self.encode(head)
        message: dict = {"role": "assistant", "content": ""}
        for block in group:
            if isinstance(block, Thinking):
                message["reasoning_content"] = block.text
            elif isinstance(block, Text):
                message["content"] = block.text
            elif isinstance(block, ToolCall):
                message.setdefault("tool_calls", []).append(
                    {
                        "id": block.id,
                        "type": "function",
                        "function": {
                            "name": block.name,
                            "arguments": block.arguments_json,
                        },
                    }
                )
        return message


def _model_text(block: Block | ToolBlocks) -> bool:
    return isinstance(block, Text) and block.source == "model"


def _unsupported(block: Instruction, first: bool) -> bool:
    return block.source == "developer" or not first
