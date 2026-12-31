"""Shared Chat Completions wire format. Profiles own validation and policy."""

import json
from collections.abc import Sequence

from ..core import Block, Instruction, Text, Thinking
from ..tools import TOOL_BLOCKS, ToolBlocks, ToolCall, ToolDefinition, ToolResult
from .base import ChatProfile


class ToolChatProfile(ChatProfile[ToolBlocks]):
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

    def _thinking(self, name: str, text: str) -> Thinking:
        return Thinking(text)

    def decode(self, message: dict) -> tuple[Block | ToolBlocks, ...]:
        blocks: list[Block | ToolBlocks] = []
        for name in ("reasoning_content", "reasoning"):
            if message.get(name):
                blocks.append(self._thinking(name, message[name]))
                break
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

    def encode_group(self, group: Sequence[Block | ToolBlocks], *, first: bool) -> dict:
        head = group[0]
        if isinstance(head, ToolResult):
            return {
                "role": "tool",
                "tool_call_id": head.call_id,
                "content": head.content,
            }
        if isinstance(head, Instruction):
            return self.encode(head)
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
