"""Anthropic Messages content blocks and client-side deferred tool discovery."""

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


@dataclass(frozen=True, slots=True, init=False)
class ToolReferenceResult(ToolReply):
    """Answer a discovery call with references to previously declared tools."""

    kind: ClassVar[str] = "messages.tool_reference_result"
    names: tuple[str, ...]

    def __init__(self, call_id: str, names: Sequence[str]):
        ToolReply.__init__(self, call_id)
        if isinstance(names, str) or not isinstance(names, Sequence) or not names:
            raise ValueError("Expected one or more tool names")
        if any(not isinstance(n, str) or not n.strip() for n in names):
            raise ValueError("Invalid tool name")
        if len(set(names)) != len(names):
            raise ValueError("Duplicate tool reference")
        object.__setattr__(self, "names", tuple(names))


@dataclass(frozen=True, slots=True)
class ThinkingPart(ExtensionBlock):
    """Retain a signed or redacted thinking block for exact replay after export."""

    kind: ClassVar[str] = "messages.thinking"
    source: ClassVar[str] = "model"
    item_json: str = field(repr=False)

    def __post_init__(self):
        match json.loads(self.item_json):
            case {"type": "thinking", "thinking": str(), "signature": str()}:
                return
            case {"type": "redacted_thinking", "data": str(data)} if data:
                return
            case _:
                raise ValueError("Invalid Messages thinking block")


type MessageBlocks = ToolBlocks | ToolReferenceResult | ThinkingPart


@dataclass(slots=True)
class MessagesState:
    system: list[bytes] = field(default_factory=list, repr=False)
    tools: dict[str, bytes] = field(default_factory=dict, repr=False)
    messages: list[bytes] = field(default_factory=list, repr=False)
    last_role: str | None = None
    call_ids: set[str] = field(default_factory=set)
    pending: set[str] = field(default_factory=set)
    deferred: set[str] = field(default_factory=set)
    loaded: set[str] = field(default_factory=set)


@dataclass(frozen=True)
class MessagesProfile:
    request_options: Mapping[str, object] = field(default_factory=dict)
    deferred_tools: frozenset[str] = frozenset()
    late_tools: Literal["reject", "defer", "eager"] = "reject"

    def __post_init__(self):
        reserved = {"model", "system", "messages", "tools", "max_tokens", "stream"}
        if reserved.intersection(self.request_options):
            raise ValueError("Use the client and ledger for reserved Messages fields")
        if self.late_tools not in ("reject", "defer", "eager"):
            raise ValueError("Unknown late tool policy")

    @property
    def block_set(self) -> BlockSet[MessageBlocks]:
        return BlockSet(
            (
                Instruction,
                Text,
                Thinking,
                *TOOL_BLOCKS,
                ToolReferenceResult,
                ThinkingPart,
            ),
            self._validate_history,
        )

    def _validate_history(self, blocks: Sequence[Block | MessageBlocks]) -> None:
        self.validate_append(MessagesState(), blocks)

    def _deferred(self, name: str, late: bool) -> bool:
        return name in self.deferred_tools or (late and self.late_tools == "defer")

    def validate_append(
        self, state: MessagesState, blocks: Sequence[Block | MessageBlocks]
    ) -> None:
        names, ids, loaded, deferred = set(), set(), set(), set()
        pending = state.pending.copy()
        last = state.last_role
        for block in blocks:
            if isinstance(block, ToolDefinition):
                if block.name in names or block.name in state.tools:
                    raise ValueError("Duplicate tool definition")
                if self._deferred(block.name, late=last is not None):
                    deferred.add(block.name)
                elif last is not None and self.late_tools == "reject":
                    raise ValueError("Choose a policy for late tool definitions")
                names.add(block.name)
                continue
            if isinstance(block, Instruction):
                if block.source != "system":
                    raise ValueError("Messages has no developer role")
                if last is None:
                    continue
                if last not in ("user", "system"):
                    raise ValueError(
                        "Mid-conversation system instructions must follow a user turn"
                    )
            if isinstance(block, ToolReply):
                if block.call_id not in pending:
                    raise ValueError("Unknown or resolved tool call ID")
                pending.remove(block.call_id)
                if isinstance(block, ToolReferenceResult):
                    for name in block.names:
                        if name not in state.deferred and name not in deferred:
                            raise ValueError("Expected a declared deferred tool")
                    loaded.update(block.names)
            elif pending and (last != "assistant" or block.source != "model"):
                raise ValueError("Resolve pending tool calls before continuing")
            elif isinstance(block, ToolCall):
                if block.name not in names and block.name not in state.tools:
                    raise ValueError("Undeclared tool")
                if (block.name in state.deferred or block.name in deferred) and (
                    block.name not in state.loaded and block.name not in loaded
                ):
                    raise ValueError("Deferred tool has not been loaded")
                if block.id in ids or block.id in state.call_ids:
                    raise ValueError("Duplicate tool call ID")
                ids.add(block.id)
                pending.add(block.id)
            role = self.role(block)
            if last is None and role != "user":
                raise ValueError("Messages history must start with a user turn")
            if last == "system" and role == "user":
                raise ValueError(
                    "Expected an assistant after a mid-conversation system instruction"
                )
            last = role

    def validate_generation(self, state: MessagesState) -> None:
        if state.pending:
            raise ValueError("Resolve pending tool calls before generating")
        if state.last_role not in ("user", "system"):
            raise ValueError("Expected a user turn before generating")

    def role(self, block: Block | MessageBlocks) -> str:
        if isinstance(block, Instruction):
            return block.source
        return "assistant" if block.source == "model" else "user"

    def tool(self, block: ToolDefinition, *, late: bool = False) -> dict:
        tool = {
            "name": block.name,
            "description": block.description,
            "input_schema": block.input_schema,
        }
        if self._deferred(block.name, late):
            tool["defer_loading"] = True
        return tool

    def encode(self, block: Block | MessageBlocks) -> dict:
        if isinstance(block, (Instruction, Text)):
            return {"type": "text", "text": block.text}
        if isinstance(block, Thinking):
            return {"type": "thinking", "thinking": block.text, "signature": ""}
        if isinstance(block, ThinkingPart):
            return json.loads(block.item_json)
        if isinstance(block, ToolCall):
            return {
                "type": "tool_use",
                "id": block.id,
                "name": block.name,
                "input": block.arguments,
            }
        if isinstance(block, (ToolReferenceResult, ToolResult)):
            content: str | list[dict]
            if isinstance(block, ToolReferenceResult):
                content = [
                    {"type": "tool_reference", "tool_name": n} for n in block.names
                ]
            else:
                content = block.content
            return {
                "type": "tool_result",
                "tool_use_id": block.call_id,
                "content": content,
            }
        raise TypeError("Expected a Messages content block")

    def decode(self, item: dict) -> Block | MessageBlocks:
        match item:
            case {"type": "text", "text": str(text)}:
                return Text("model", text)
            case {"type": "tool_use", "id": call_id, "name": name, "input": args}:
                return ToolCall(call_id, name, args)
            case {"type": "thinking", "thinking": str(text)} if (
                item.get("signature", "") == ""
            ):
                return Thinking(text)
            case {"type": "thinking" | "redacted_thinking"}:
                return ThinkingPart(json.dumps(item, ensure_ascii=False))
            case _:
                raise ValueError("Unsupported Messages output block")
