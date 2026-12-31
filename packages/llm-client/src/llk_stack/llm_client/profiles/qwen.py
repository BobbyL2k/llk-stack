from dataclasses import dataclass
from typing import Literal

from .chat_completion import _ValidatedChatProfile


@dataclass(frozen=True)
class Qwen38FlashNext(_ValidatedChatProfile):
    """Qwen3.8-Flash-Next on servers accepting chat_template_kwargs.

    Unsupported instructions are rejected by default. "client" lowers them
    to user messages in place. "api" delegates role handling to the server.
    """

    _label = "Qwen"
    enable_thinking: bool = True
    preserve_thinking: bool = True
    reasoning_effort: Literal["low", "medium", "xhigh"] | None = None

    instruction_policy: Literal["strict", "client", "api"] = "strict"

    deferred_tools: frozenset[str] = frozenset()
    tool_loading_policy: Literal["strict", "client"] = "strict"

    def __post_init__(self):
        super().__post_init__()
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
