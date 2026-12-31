from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Literal

from ..core import Block, Text, Thinking
from .base import ChatProfile, ChatState


@dataclass(frozen=True)
class Qwen38FlashNext(ChatProfile):
    """Qwen3.8-Flash-Next on servers accepting chat_template_kwargs."""

    enable_thinking: bool = True
    preserve_thinking: bool = True
    reasoning_effort: Literal["low", "medium", "xhigh"] | None = None

    def __post_init__(self):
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

    def decode(self, message: dict) -> tuple[Block, ...]:
        answer = super().decode(message)
        thinking = message.get("reasoning_content") or message.get("reasoning")
        return (Thinking(thinking), *answer) if thinking else answer

    def can_extend(self, block: Block) -> bool:
        return isinstance(block, Thinking)

    def validate_generation(self, state: ChatState) -> None:
        if state.trailing is not None and state.trailing.kind == Thinking.kind:
            raise ValueError(
                "Incomplete Qwen turn. Append model text after the Thinking block "
                "or trim the block before generating."
            )

    def messages(self, blocks: Iterable[Block]) -> Iterator[dict]:
        """Pair reasoning with the following answer in a single assistant message."""
        pending = None
        for block in blocks:
            if pending is not None:
                if isinstance(block, Text) and block.source == "model":
                    pending["content"] = block.text
                    yield pending
                    pending = None
                    continue
                yield pending
                pending = None
            if isinstance(block, Thinking):
                pending = {
                    "role": "assistant",
                    "content": "",
                    "reasoning_content": block.text,
                }
            else:
                yield self.encode(block)
        if pending is not None:
            yield pending
