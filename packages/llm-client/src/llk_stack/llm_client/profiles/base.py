from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Never

from ..core import Block, BlockSet, ExtensionBlock, Instruction, Text
from ._discovery import Catalog


@dataclass(slots=True)
class ChatState[B: ExtensionBlock = Never]:
    messages: list[bytes] = field(default_factory=list)
    tail: tuple[Block | B, ...] = ()
    tools: dict[str, bytes] = field(default_factory=dict)
    call_ids: set[str] = field(default_factory=set)
    catalog: Catalog = field(default_factory=Catalog)
    pending: set[str] = field(default_factory=set)

    @property
    def trailing(self) -> Block | B | None:
        return self.tail[-1] if self.tail else None


@dataclass(frozen=True, slots=True)
class ChatProfile[B: ExtensionBlock = Never]:
    """Message and request conventions for a chat completion endpoint."""

    @property
    def block_types(self) -> tuple[type[Block | B], ...]:
        return (Instruction, Text)

    @property
    def block_set(self) -> BlockSet[B]:
        return BlockSet(self.block_types, self._validate_history)

    def _validate_history(self, blocks: Sequence[Block | B]) -> None:
        self.validate_append(ChatState(), blocks)

    @property
    def client_deferred(self) -> frozenset[str]:
        return frozenset()

    def upfront_tool(self, block: Block | B) -> dict | None:
        """Return a request-wide declaration, or keep this block in the message stream."""
        return None

    def options(self) -> dict[str, object]:
        return {}

    def decode(self, message: dict) -> tuple[Block | B, ...]:
        if message.get("tool_calls"):
            raise ValueError("Tool calls are unsupported by this profile")
        content = message["content"]
        return (Text("model", content),) if content else ()

    def joins(self, previous: Block | B, block: Block | B) -> bool:
        """Whether two adjacent blocks share a native message."""
        return False

    def validate_append(self, state: ChatState[B], blocks: Sequence[Block | B]) -> None:
        """Check the incoming batch before conversion without changing state."""

    def validate_generation(self, state: ChatState[B]) -> None:
        """Raise ValueError for invalid generation boundaries without modifying state."""

    def encode(self, block: Block | B) -> dict:
        if not isinstance(block, (Instruction, Text)):
            raise TypeError("Unsupported block for this profile")
        role = "assistant" if block.source == "model" else block.source
        return {"role": role, "content": block.text}

    def encode_group(self, group: Sequence[Block | B], *, first: bool) -> dict:
        return self.encode(group[0])

    def messages(
        self, blocks: Iterable[Block | B], *, at_start: bool = True
    ) -> Iterator[tuple[tuple[Block | B, ...], dict]]:
        group: list[Block | B] = []
        for block in blocks:
            if group and not self.joins(group[-1], block):
                yield tuple(group), self.encode_group(group, first=at_start)
                at_start = False
                group = []
            group.append(block)
        if group:
            yield tuple(group), self.encode_group(group, first=at_start)
