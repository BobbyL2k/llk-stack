from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from ..core import Block, Instruction, Thinking
from ..tools import ToolBlocks, ToolCall, ToolDefinition, ToolReply
from ._tool_chat import ToolChatProfile
from .base import ChatState


@dataclass(frozen=True)
class Qwen38FlashNext(ToolChatProfile):
    """Qwen3.8-Flash-Next on servers accepting chat_template_kwargs.

    Unsupported instructions are rejected by default. "client" lowers them
    to user messages in place. "api" delegates role handling to the server.
    """

    enable_thinking: bool = True
    preserve_thinking: bool = True
    reasoning_effort: Literal["low", "medium", "xhigh"] | None = None

    instruction_policy: Literal["strict", "client", "api"] = "strict"

    deferred_tools: frozenset[str] = frozenset()
    tool_loading_policy: Literal["strict", "client"] = "strict"

    @property
    def client_deferred(self) -> frozenset[str]:
        return (
            self.deferred_tools if self.tool_loading_policy == "client" else frozenset()
        )

    def __post_init__(self):
        if self.tool_loading_policy not in ("strict", "client"):
            raise ValueError("Unknown tool loading policy")
        if self.tool_loading_policy == "strict" and self.deferred_tools:
            raise ValueError("Choose client loading to defer Qwen tools")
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

    def validate_append(
        self, state: ChatState[ToolBlocks], blocks: Sequence[Block | ToolBlocks]
    ) -> None:
        state.catalog.validate(blocks, self.client_deferred)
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
                and not isinstance(block, ToolReply)
                and not (
                    isinstance(block, ToolDefinition)
                    and block.name in self.client_deferred
                )
                and not (isinstance(previous, ToolCall) and isinstance(block, ToolCall))
            ):
                raise ValueError("Resolve pending tool calls before continuing")
            if isinstance(block, ToolDefinition):
                if not definitions_open and block.name not in self.client_deferred:
                    raise ValueError("Qwen requires upfront tool definitions")
                if (
                    block.name in names
                    or block.name in state.tools
                    or block.name in state.catalog.definitions
                ):
                    raise ValueError(f"Duplicate tool definition: {block.name}")
                names.add(block.name)
                continue
            if isinstance(block, ToolCall):
                if (
                    block.name not in names
                    and block.name not in state.tools
                    and block.name not in state.catalog.definitions
                ):
                    raise ValueError(f"Undeclared tool: {block.name}")
                if block.id in ids or block.id in state.call_ids:
                    raise ValueError(f"Duplicate tool call ID: {block.id}")
                ids.add(block.id)
                pending.add(block.id)
            elif isinstance(block, ToolReply):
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
        message = super().encode_group(group, first=first)
        head = group[0]
        if (
            isinstance(head, Instruction)
            and self.instruction_policy == "client"
            and _unsupported(head, first)
        ):
            message["role"] = "user"
        return message


def _unsupported(block: Instruction, first: bool) -> bool:
    return block.source == "developer" or not first
