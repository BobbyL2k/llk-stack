import json
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from typing import ClassVar, Literal, Self, overload


@dataclass(frozen=True, slots=True)
class Instruction:
    source: Literal["system", "developer"]
    kind: ClassVar[str] = "instruction"
    text: str

    def __post_init__(self):
        if self.source not in ("system", "developer") or not isinstance(self.text, str):
            raise ValueError("Invalid instruction")


@dataclass(frozen=True, slots=True)
class Text:
    source: Literal["user", "model"]
    kind: ClassVar[str] = "text"
    text: str

    def __post_init__(self):
        if self.source not in ("user", "model") or not isinstance(self.text, str):
            raise ValueError("Invalid text block")


@dataclass(frozen=True, slots=True)
class Thinking:
    """Model reasoning retained for replay, excluded from visible answer text."""

    kind: ClassVar[str] = "thinking"
    text: str = field(repr=False)
    source: Literal["model"] = field(default="model", init=False)

    def __post_init__(self):
        if not isinstance(self.text, str):
            raise TypeError("Invalid thinking block")


type Block = Instruction | Text | Thinking


@dataclass(frozen=True, slots=True)
class Ledger:
    blocks: tuple[Block, ...] = ()

    def __post_init__(self):
        if not isinstance(self.blocks, tuple) or not all(
            isinstance(b, (Text, Instruction, Thinking)) for b in self.blocks
        ):
            raise ValueError("Expected a tuple of blocks")

    def replace(self, start: int, stop: int, *blocks: Block) -> Ledger:
        if not 0 <= start <= stop <= len(self.blocks):
            raise IndexError("Invalid block range")
        return Ledger(self.blocks[:start] + blocks + self.blocks[stop:])

    def to_bytes(self) -> bytes:
        items = [dict(kind=b.kind, **asdict(b)) for b in self.blocks]
        return json.dumps({"version": 1, "blocks": items}, ensure_ascii=False).encode()

    @classmethod
    def from_bytes(cls, data: bytes) -> Ledger:
        obj = json.loads(data)
        if (
            not isinstance(obj, dict)
            or obj.get("version") != 1
            or not isinstance(obj.get("blocks"), list)
        ):
            raise ValueError("Unsupported ledger format")
        blocks: list[Block] = []
        for item in obj["blocks"]:
            match item:
                case {"kind": "text", "source": source, "text": text}:
                    blocks.append(Text(source, text))
                case {"kind": "instruction", "source": source, "text": text}:
                    blocks.append(Instruction(source, text))
                case {"kind": "thinking", "source": "model", "text": str(text)}:
                    blocks.append(Thinking(text))
                case _:
                    raise ValueError("Invalid ledger block")
        return cls(tuple(blocks))


@dataclass(frozen=True, slots=True)
class Usage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_tokens: int | None = None
    reasoning_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class Result:
    blocks: tuple[Block, ...]
    finish_reason: str
    usage: Usage

    @property
    def text(self) -> str:
        return "".join(b.text for b in self.blocks if isinstance(b, Text))


class Client[P](ABC):
    """P is the complete native state of one session.

    Updates may reuse mutable state, but must leave it unchanged on failure
    or cancellation. Forks must be isolated before either session writes.
    """

    @abstractmethod
    def initial_state(self) -> P: ...

    @abstractmethod
    def append(self, state: P, blocks: Sequence[Block]) -> P:
        """Apply only the new blocks and return the resulting state."""
        ...

    @abstractmethod
    def fork_state(self, state: P) -> P: ...

    def trim_state(self, state: P, blocks: Sequence[Block], n: int) -> P:
        """Keep the first n blocks. Treat the full session history as read-only."""
        return self.append(self.initial_state(), blocks[:n])

    @abstractmethod
    async def generate(
        self, state: P, max_output_tokens: int | None
    ) -> tuple[Result, P]:
        """Return the result and state already including the generated output."""
        ...

    @abstractmethod
    async def aclose(self) -> None: ...
    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc):
        await self.aclose()

    def session(self, history: Ledger = Ledger()) -> Session[P]:
        session = Session(self, self.initial_state())
        session.append(*history.blocks)
        return session


class _BlockView(Sequence[Block]):
    def __init__(self, blocks: list[Block]):
        self._blocks = blocks

    def __len__(self) -> int:
        return len(self._blocks)

    @overload
    def __getitem__(self, index: int) -> Block: ...
    @overload
    def __getitem__(self, index: slice) -> Sequence[Block]: ...
    def __getitem__(self, index: int | slice) -> Block | Sequence[Block]:
        return self._blocks[index]


class Session[P]:
    def __init__(self, client: Client[P], state: P):
        self._client = client
        self._blocks: list[Block] = []
        self._state = state
        self._busy = False

    @property
    def blocks(self) -> Sequence[Block]:
        """Live read-only history. Save len(session.blocks) to trim back later."""
        return _BlockView(self._blocks)

    def _check_idle(self) -> None:
        if self._busy:
            raise RuntimeError("Generation already in progress")

    def append(self, *blocks: Block) -> None:
        self._check_idle()
        if blocks:
            self._state = self._client.append(self._state, blocks)
            self._blocks.extend(blocks)

    def export(self) -> Ledger:
        return Ledger(tuple(self._blocks))

    def fork(self) -> Session[P]:
        """Branch from the current history using the same client."""
        self._check_idle()
        branch = Session(self._client, self._client.fork_state(self._state))
        branch._blocks = self._blocks.copy()
        return branch

    def trim(self, n: int) -> None:
        """Keep the first n ledger blocks and discard everything after them."""
        self._check_idle()
        if not 0 <= n <= len(self._blocks):
            raise IndexError("Invalid prefix length")
        if n < len(self._blocks):
            self._state = self._client.trim_state(self._state, self.blocks, n)
            del self._blocks[n:]

    async def generate(self, *, max_output_tokens: int | None = None) -> Result:
        self._check_idle()
        if not self._blocks:
            raise ValueError("Empty context")
        if max_output_tokens is not None and max_output_tokens <= 0:
            raise ValueError("Expected a positive token limit")
        self._busy = True
        try:
            result, self._state = await self._client.generate(
                self._state, max_output_tokens
            )
            self._blocks.extend(result.blocks)
            return result
        finally:
            self._busy = False
