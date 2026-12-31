"""Permissive Chat Completions profile for controlled capability experiments."""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import ClassVar, Literal

from ..core import Block, Thinking
from ..tools import ToolBlocks, ToolDefinition, ToolResult
from ._tool_chat import ToolChatProfile


@dataclass(frozen=True, slots=True)
class SearchOutput(ToolResult):
    """A tool result whose JSON array of declarations is sent as a search part."""

    kind: ClassVar[str] = "probe.search_output"


@dataclass(frozen=True, slots=True)
class ReportedThinking(Thinking):
    """Expose which response field carried reasoning without printing its text."""

    field_name: str


@dataclass(frozen=True)
class ProbeProfile(ToolChatProfile):
    """Exercise wire features without a specific model's local restrictions.

    Use only with synthetic sessions. The harness never executes returned calls.
    """

    request_options: Mapping[str, object] = field(default_factory=dict)
    reasoning_field: Literal["reasoning", "reasoning_content"] = "reasoning_content"
    inline_tools: frozenset[str] = frozenset()
    deferred_tools: frozenset[str] = frozenset()

    tool_loading_policy: Literal["api", "client"] = "api"

    @property
    def client_deferred(self) -> frozenset[str]:
        return (
            self.deferred_tools if self.tool_loading_policy == "client" else frozenset()
        )

    def __post_init__(self):
        if self.tool_loading_policy not in ("api", "client"):
            raise ValueError("Unknown tool loading policy")
        if self.reasoning_field not in ("reasoning", "reasoning_content"):
            raise ValueError("Unknown reasoning field")
        reserved = {"model", "messages", "tools", "max_tokens", "stream"}
        if reserved.intersection(self.request_options):
            raise ValueError("Use the client and ledger for reserved request fields")
        if self.inline_tools & self.deferred_tools:
            raise ValueError("Choose inline or deferred placement for each tool")

    @property
    def block_types(self) -> tuple[type[Block | ToolBlocks], ...]:
        return (*super().block_types, SearchOutput, ReportedThinking)

    def options(self) -> dict[str, object]:
        return dict(self.request_options)

    def _thinking(self, name: str, text: str) -> Thinking:
        return ReportedThinking(text, name)

    def upfront_tool(self, block: Block | ToolBlocks) -> dict | None:
        if isinstance(block, ToolDefinition) and block.name in self.inline_tools:
            return None
        tool = super().upfront_tool(block)
        if (
            self.tool_loading_policy == "api"
            and tool
            and tool["function"]["name"] in self.deferred_tools
        ):
            tool["function"]["defer_loading"] = True
        return tool

    def encode_group(self, group: Sequence[Block | ToolBlocks], *, first: bool) -> dict:
        head = group[0]
        if isinstance(head, ToolDefinition):
            return {"role": "system", "tools": [super().upfront_tool(head)]}
        message = super().encode_group(group, first=first)
        if isinstance(head, SearchOutput):
            tools = json.loads(head.content)
            if not isinstance(tools, list):
                raise TypeError("Expected a list of search results")
            message["content"] = [{"type": "tool_search_output", "tools": tools}]
        if "reasoning_content" in message and self.reasoning_field == "reasoning":
            message["reasoning"] = message.pop("reasoning_content")
        return message
