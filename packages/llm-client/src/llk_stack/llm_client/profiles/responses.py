"""Text, reasoning and function items for non-streaming Responses requests."""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import ClassVar, Literal

from ..core import Block, BlockSet, ExtensionBlock, Instruction, Text, Thinking
from ..tools import (
    TOOL_BLOCKS,
    ToolBlocks,
    ToolCall,
    ToolDefinition,
    ToolReply,
    ToolResult,
)
from ._discovery import Catalog


def _texts(parts: object, kind: str) -> str:
    if not isinstance(parts, list):
        raise TypeError("Expected an array of content parts")
    texts = []
    for part in parts:
        if not isinstance(part, dict) or part.get("type") != kind:
            raise ValueError("Unexpected Responses content part")
        text = part.get("text")
        if not isinstance(text, str):
            raise TypeError("Expected a text part")
        texts.append(text)
    return "".join(texts)


def _channels(item: dict) -> tuple[str, ...]:
    fields = []
    for key, kind in (("content", "reasoning_text"), ("summary", "summary_text")):
        parts = item.get(key)
        if parts is not None and _texts(parts, kind).strip():
            fields.append("reasoning." + key)
    encrypted = item.get("encrypted_content")
    if encrypted is not None:
        if not isinstance(encrypted, str):
            raise ValueError("Invalid encrypted reasoning")
        if encrypted:
            fields.append("reasoning.encrypted_content")
    return tuple(fields)


@dataclass(frozen=True, slots=True)
class ReasoningItem(ExtensionBlock):
    """Retain summary-only, encrypted or mixed reasoning losslessly across export."""

    kind: ClassVar[str] = "responses.reasoning"
    source: ClassVar[str] = "model"
    item_json: str = field(repr=False)

    def __post_init__(self):
        item = json.loads(self.item_json)
        if not isinstance(item, dict) or item.get("type") != "reasoning":
            raise ValueError("Expected a Responses reasoning item")
        _channels(item)


type ResponseBlocks = ToolBlocks | ReasoningItem


@dataclass(slots=True)
class ResponsesState:
    items: list[bytes] = field(default_factory=list, repr=False)
    tools: dict[str, bytes] = field(default_factory=dict)
    defined: set[str] = field(default_factory=set)
    call_ids: set[str] = field(default_factory=set)
    catalog: Catalog = field(default_factory=Catalog)
    pending: set[str] = field(default_factory=set)
    previous_id: str | None = field(default=None, repr=False)
    sent: int = 0


@dataclass(frozen=True)
class ResponsesProfile:
    """Replay the full item sequence by default. Server-side continuation is opt-in."""

    request_options: Mapping[str, object] = field(default_factory=dict)
    use_previous_response_id: bool = False
    omit_empty_reasoning_summary: bool = False
    deferred_tools: frozenset[str] = frozenset()
    inline_tools: frozenset[str] = frozenset()

    tool_loading_policy: Literal["api", "client"] = "api"

    @property
    def client_deferred(self) -> frozenset[str]:
        return (
            self.deferred_tools if self.tool_loading_policy == "client" else frozenset()
        )

    def __post_init__(self):
        if self.tool_loading_policy not in ("api", "client"):
            raise ValueError("Unknown tool loading policy")
        if not isinstance(self.use_previous_response_id, bool) or not isinstance(
            self.omit_empty_reasoning_summary, bool
        ):
            raise TypeError("Expected boolean Responses profile flags")
        reserved = {
            "model",
            "input",
            "tools",
            "max_output_tokens",
            "stream",
            "background",
            "store",
            "previous_response_id",
            "conversation",
        }
        if reserved.intersection(self.request_options):
            raise ValueError("Use the client and ledger for reserved Responses fields")
        if self.inline_tools & self.deferred_tools:
            raise ValueError("Choose inline or deferred placement for each tool")

    @property
    def block_set(self) -> BlockSet[ResponseBlocks]:
        return BlockSet(
            (Instruction, Text, Thinking, *TOOL_BLOCKS, ReasoningItem),
            self._validate_history,
        )

    def _validate_history(self, blocks: Sequence[Block | ResponseBlocks]) -> None:
        self.validate_append(ResponsesState(), blocks)

    def validate_append(
        self, state: ResponsesState, blocks: Sequence[Block | ResponseBlocks]
    ) -> None:
        state.catalog.validate(blocks, self.client_deferred)
        names = set()
        ids = set()
        pending = state.pending.copy()
        for block in blocks:
            if isinstance(block, ToolDefinition):
                if block.name in names or block.name in state.defined:
                    raise ValueError("Duplicate tool definition")
                names.add(block.name)
            elif isinstance(block, ToolCall):
                if block.name not in names and block.name not in state.defined:
                    raise ValueError("Undeclared tool")
                if block.id in ids or block.id in state.call_ids:
                    raise ValueError("Duplicate tool call ID")
                ids.add(block.id)
                pending.add(block.id)
            elif isinstance(block, ToolReply):
                if block.call_id not in pending:
                    raise ValueError("Unknown or resolved tool call ID")
                pending.remove(block.call_id)
            elif pending and block.source != "model":
                raise ValueError("Resolve pending tool calls before continuing")

    def validate_generation(self, state: ResponsesState) -> None:
        if state.pending:
            raise ValueError("Resolve pending tool calls before generating")
        if len(state.items) == state.sent:
            raise ValueError("Expected new input items before generating")

    def prepare_item(self, item: dict) -> dict:
        """Apply the same replay policy to generated items and imported history."""
        if (
            self.omit_empty_reasoning_summary
            and item.get("type") == "reasoning"
            and item.get("summary") == []
            and item.get("content")
            and not item.get("encrypted_content")
        ):
            # Some gateways drop content when they see an empty summary.
            return {key: value for key, value in item.items() if key != "summary"}
        return item

    def upfront_tool(self, definition: ToolDefinition) -> dict | None:
        if definition.name in self.inline_tools:
            return None
        return self.tool(definition)

    def tool(self, definition: ToolDefinition) -> dict:
        tool = {
            "type": "function",
            "name": definition.name,
            "description": definition.description,
            "parameters": definition.input_schema,
        }
        if self.tool_loading_policy == "api" and definition.name in self.deferred_tools:
            tool["defer_loading"] = True
        return tool

    def encode(self, block: Block | ResponseBlocks) -> dict:
        if isinstance(block, ToolDefinition):
            return {
                "type": "additional_tools",
                "role": "developer",
                "tools": [self.tool(block)],
            }
        if isinstance(block, (Instruction, Text)):
            assistant = block.source == "model"
            return {
                "type": "message",
                "role": "assistant" if assistant else block.source,
                "content": [
                    {
                        "type": "output_text" if assistant else "input_text",
                        "text": block.text,
                    }
                ],
            }
        if isinstance(block, Thinking):
            return {
                "type": "reasoning",
                "summary": [],
                "content": [{"type": "reasoning_text", "text": block.text}],
            }
        if isinstance(block, ReasoningItem):
            return json.loads(block.item_json)
        if isinstance(block, ToolCall):
            return {
                "type": "function_call",
                "call_id": block.id,
                "name": block.name,
                "arguments": block.arguments_json,
            }
        if isinstance(block, ToolResult):
            return {
                "type": "function_call_output",
                "call_id": block.call_id,
                "output": block.content,
            }
        raise TypeError("Expected a Responses input item")

    def decode(self, item: dict) -> Block | ResponseBlocks:
        match item.get("type"):
            case "message":
                if item.get("role") != "assistant":
                    raise ValueError("Expected an assistant message")
                parts = item["content"]
                if (
                    isinstance(parts, list)
                    and len(parts) == 1
                    and parts[0].get("type") == "refusal"
                ):
                    return Text("model", parts[0]["refusal"])
                return Text("model", _texts(item["content"], "output_text"))
            case "function_call":
                args = item["arguments"]
                return ToolCall(
                    item["call_id"],
                    item["name"],
                    json.loads(args) if isinstance(args, str) else args,
                )
            case "reasoning":
                if _channels(item) == ("reasoning.content",):
                    return Thinking(_texts(item["content"], "reasoning_text"))
                return ReasoningItem(json.dumps(item, ensure_ascii=False))
            case _:
                raise ValueError("Unsupported Responses output item")
