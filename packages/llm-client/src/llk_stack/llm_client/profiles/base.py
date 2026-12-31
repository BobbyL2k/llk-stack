from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field

from ..core import Block, Instruction, Text


@dataclass(slots=True)
class ChatState:
    messages: list[bytes] = field(default_factory=list)
    trailing: Block | None = None


@dataclass(frozen=True, slots=True)
class ChatProfile:
    """Message and request conventions for a chat completion endpoint."""

    def options(self) -> dict[str, object]:
        return {}

    def decode(self, message: dict) -> tuple[Block, ...]:
        content = message["content"]
        return (Text("model", content),) if content else ()

    def can_extend(self, block: Block) -> bool:
        """Whether another append may complete this trailing block's message."""
        return False

    def validate_append(self, state: ChatState, blocks: Sequence[Block]) -> None:
        """Check the incoming batch before conversion without changing state."""

    def validate_generation(self, state: ChatState) -> None:
        """Raise ValueError for invalid generation boundaries without modifying state."""

    def encode(self, block: Block) -> dict:
        if not isinstance(block, (Instruction, Text)):
            raise TypeError("This profile cannot replay thinking blocks")
        role = "assistant" if block.source == "model" else block.source
        return {"role": role, "content": block.text}

    def messages(
        self, blocks: Iterable[Block], *, at_start: bool = True
    ) -> Iterator[dict]:
        for block in blocks:
            yield self.encode(block)
