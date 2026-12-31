"""Experimental Responses input shapes. Only use with synthetic conversations."""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import ClassVar, Literal

from ..core import Block, BlockSet, Thinking
from ..tools import ToolCall, ToolDefinition
from .probe import SearchOutput
from .responses import ResponseBlocks, ResponsesProfile, ResponsesState


@dataclass(frozen=True, slots=True, init=False)
class SearchCall(ToolCall):
    """A native client search, distinct from an ordinary function with the same name."""

    kind: ClassVar[str] = "probe.responses_search_call"


@dataclass(frozen=True)
class ResponsesProbeProfile(ResponsesProfile):
    reasoning_field: Literal["content", "summary"] = "content"
    client_search: bool = False

    def __post_init__(self):
        super().__post_init__()
        if self.reasoning_field not in ("content", "summary"):
            raise ValueError("Unknown Responses reasoning channel")

    @property
    def block_set(self) -> BlockSet[ResponseBlocks]:
        return BlockSet((*super().block_set.types, SearchCall, SearchOutput))

    def validate_append(
        self, state: ResponsesState, blocks: Sequence[Block | ResponseBlocks]
    ) -> None:
        """Let the route answer synthetic requests. Inspect even unexpected calls."""

    def decode(self, item: dict) -> Block | ResponseBlocks:
        if self.client_search and item.get("type") == "tool_search_call":
            if item.get("execution") != "client":
                raise ValueError("Expected a client-executed tool search")
            return SearchCall(item["call_id"], "search_tools", item["arguments"])
        return super().decode(item)

    def upfront_tool(self, definition: ToolDefinition) -> dict | None:
        if self.client_search and definition.name == "search_tools":
            return {
                "type": "tool_search",
                "execution": "client",
                "description": definition.description,
                "parameters": definition.input_schema,
            }
        return super().upfront_tool(definition)

    def encode(self, block: Block | ResponseBlocks) -> dict:
        if isinstance(block, Thinking) and self.reasoning_field == "summary":
            return {
                "type": "reasoning",
                "summary": [{"type": "summary_text", "text": block.text}],
            }
        if (
            self.client_search
            and isinstance(block, ToolCall)
            and block.name == "search_tools"
        ):
            return {
                "type": "tool_search_call",
                "execution": "client",
                "call_id": block.id,
                "status": "completed",
                "arguments": block.arguments,
            }
        if isinstance(block, SearchOutput):
            tools = json.loads(block.content)
            if not self.client_search or not isinstance(tools, list):
                raise ValueError("Expected client search results")
            return {
                "type": "tool_search_output",
                "execution": "client",
                "call_id": block.call_id,
                "status": "completed",
                "tools": tools,
            }
        return super().encode(block)
