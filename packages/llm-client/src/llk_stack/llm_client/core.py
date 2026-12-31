import json
from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from typing import (
    TYPE_CHECKING,
    ClassVar,
    Generic,
    Literal,
    Never,
    Self,
    TypeVar,
    cast,
    overload,
)

if TYPE_CHECKING:
    from .tools import ToolCall, ToolSet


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
class ExtensionBlock:
    """Base for frozen, JSON-compatible blocks with a distinct kind."""

    kind: ClassVar[str] = ""

    def to_fields(self) -> dict:
        return asdict(self)

    @classmethod
    def extension_kind(cls) -> str:
        if not cls.kind or cls.kind in (Text.kind, Instruction.kind, Thinking.kind):
            raise ValueError("Expected a distinct extension kind")
        return cls.kind


@dataclass(frozen=True, slots=True)
class BlockSet[B: ExtensionBlock = Never]:
    """Accepted block classes and optional constraints on their order."""

    types: tuple[type[Block | B], ...]
    validate_history: Callable[[Sequence[Block | B]], None] | None = None

    def validate_types(self, blocks: Sequence[Block | ExtensionBlock]) -> None:
        for index, block in enumerate(blocks):
            if type(block) not in self.types:
                raise TypeError(f"Unsupported block at index {index}: {block.kind}")

    def validate(self, blocks: Sequence[Block | ExtensionBlock]) -> None:
        self.validate_types(blocks)
        if self.validate_history is not None:
            self.validate_history(cast("Sequence[Block | B]", blocks))

    def accepts(self, blocks: Sequence[Block | ExtensionBlock]) -> bool:
        try:
            self.validate(blocks)
        except TypeError, ValueError:
            return False
        return True


# A frozen snapshot with fewer block kinds can be replayed on a wider profile.
B_co = TypeVar("B_co", bound=ExtensionBlock, covariant=True, default=Never)


@dataclass(frozen=True, slots=True)
class Ledger(Generic[B_co]):
    blocks: tuple[Block | B_co, ...] = ()

    def __post_init__(self):
        if not isinstance(self.blocks, tuple) or not all(
            isinstance(b, (Text, Instruction, Thinking, ExtensionBlock))
            for b in self.blocks
        ):
            raise ValueError("Expected a tuple of blocks")

    def replace[T: ExtensionBlock = Never](
        self, start: int, stop: int, *blocks: Block | T
    ) -> Ledger[B_co | T]:
        if not 0 <= start <= stop <= len(self.blocks):
            raise IndexError("Invalid block range")
        return Ledger(self.blocks[:start] + blocks + self.blocks[stop:])

    def compatible[T: ExtensionBlock](self, target: BlockSet[T]) -> bool:
        """Whether the target accepts this snapshot as history."""
        return target.accepts(self.blocks)

    def for_target[T: ExtensionBlock](self, target: BlockSet[T]) -> Ledger[T]:
        """Validate and narrow this immutable snapshot without rewriting it."""
        target.validate(self.blocks)
        return cast("Ledger[T]", self)

    def to_bytes(self) -> bytes:
        items = []
        for b in self.blocks:
            kind = b.extension_kind() if isinstance(b, ExtensionBlock) else b.kind
            fields = b.to_fields() if isinstance(b, ExtensionBlock) else asdict(b)
            items.append(dict(kind=kind, **fields))
        return json.dumps({"version": 1, "blocks": items}, ensure_ascii=False).encode()

    @staticmethod
    def from_bytes[T: ExtensionBlock = Never](
        data: bytes, *, extensions: tuple[type[T], ...] = ()
    ) -> Ledger[T]:
        """Only reconstruct extra kinds explicitly supplied by the caller."""
        decoders = {ext.extension_kind(): ext for ext in extensions}
        if len(decoders) != len(extensions):
            raise ValueError("Duplicate extension kind")
        obj = json.loads(data)
        if (
            not isinstance(obj, dict)
            or obj.get("version") != 1
            or not isinstance(obj.get("blocks"), list)
        ):
            raise ValueError("Unsupported ledger format")
        blocks: list[Block | T] = []
        for item in obj["blocks"]:
            match item:
                case {"kind": "text", "source": source, "text": text}:
                    blocks.append(Text(source, text))
                case {"kind": "instruction", "source": source, "text": text}:
                    blocks.append(Instruction(source, text))
                case {"kind": "thinking", "source": "model", "text": str(text)}:
                    blocks.append(Thinking(text))
                case {"kind": str(kind), **fields} if kind in decoders:
                    blocks.append(decoders[kind](**fields))
                case _:
                    raise ValueError("Invalid ledger block")
        return Ledger(tuple(blocks))


@dataclass(frozen=True, slots=True)
class Usage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_tokens: int | None = None
    reasoning_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class Result[B: ExtensionBlock = Never]:
    blocks: tuple[Block | B, ...]
    finish_reason: str
    usage: Usage

    @property
    def calls(self) -> tuple[ToolCall, ...]:
        from .tools import ToolCall

        return tuple(b for b in self.blocks if isinstance(b, ToolCall))

    @property
    def text(self) -> str:
        return "".join(b.text for b in self.blocks if isinstance(b, Text))


@dataclass(frozen=True, slots=True)
class RunResult[B: ExtensionBlock = Never]:
    stop_reason: Literal["complete", "manual", "limit"]
    pending_calls: tuple[ToolCall, ...]
    generations: tuple[Result[B], ...]

    @property
    def steps(self) -> int:
        """Model generations counted toward max_steps in this run."""
        return len(self.generations)


class Client[P, B: ExtensionBlock = Never](ABC):
    """P is the native session state. B covers shared feature or model-specific blocks.

    Updates may reuse mutable state, but must leave it unchanged on failure
    or cancellation. Forks must be isolated before either session writes.
    """

    @abstractmethod
    def initial_state(self) -> P: ...

    @abstractmethod
    def append(self, state: P, blocks: Sequence[Block | B]) -> P:
        """Apply only the new blocks and return the resulting state."""
        ...

    @abstractmethod
    def fork_state(self, state: P) -> P: ...

    def trim_state(self, state: P, blocks: Sequence[Block | B], n: int) -> P:
        """Keep the first n blocks. Treat the full session history as read-only."""
        return self.append(self.initial_state(), blocks[:n])

    @abstractmethod
    async def generate(
        self, state: P, max_output_tokens: int | None
    ) -> tuple[Result[B], P]:
        """Return the result and state already including the generated output."""
        ...

    @abstractmethod
    async def aclose(self) -> None: ...
    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc):
        await self.aclose()

    def session(self, history: Ledger[B] = Ledger()) -> Session[P, B]:
        session = Session(self, self.initial_state())
        session.append(*history.blocks)
        return session


class _BlockView[B: ExtensionBlock](Sequence[Block | B]):
    def __init__(self, blocks: list[Block | B]):
        self._blocks = blocks

    def __len__(self) -> int:
        return len(self._blocks)

    @overload
    def __getitem__(self, index: int) -> Block | B: ...
    @overload
    def __getitem__(self, index: slice) -> Sequence[Block | B]: ...
    def __getitem__(self, index: int | slice) -> Block | B | Sequence[Block | B]:
        return self._blocks[index]


class Session[P, B: ExtensionBlock = Never]:
    def __init__(self, client: Client[P, B], state: P):
        self._client = client
        self._blocks: list[Block | B] = []
        self._state = state
        self._busy = False

    @property
    def blocks(self) -> Sequence[Block | B]:
        """Live read-only history. Save len(session.blocks) to trim back later."""
        return _BlockView(self._blocks)

    @property
    def pending_calls(self) -> tuple[ToolCall, ...]:
        """Unanswered calls in request order, including after restoring a ledger."""
        from .tools import ToolCall, ToolResult

        pending = {}
        for block in self._blocks:
            if isinstance(block, ToolCall):
                pending[block.id] = block
            elif isinstance(block, ToolResult):
                pending.pop(block.call_id, None)
        return tuple(pending.values())

    def _check_idle(self) -> None:
        if self._busy:
            raise RuntimeError("Generation already in progress")

    def append(self, *blocks: Block | B) -> None:
        self._check_idle()
        self._append(blocks)

    def _append(self, blocks: Sequence[Block | B]) -> None:
        if blocks:
            self._state = self._client.append(self._state, blocks)
            self._blocks.extend(blocks)

    def compatible[T: ExtensionBlock](self, target: BlockSet[T]) -> bool:
        """Check current history without copying it or invoking the target."""
        return target.accepts(self.blocks)

    def export(self) -> Ledger[B]:
        return Ledger(tuple(self._blocks))

    def fork(self) -> Session[P, B]:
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

    async def generate(self, *, max_output_tokens: int | None = None) -> Result[B]:
        self._check_idle()
        self._busy = True
        try:
            return await self._generate(max_output_tokens)
        finally:
            self._busy = False

    async def _generate(self, max_output_tokens: int | None) -> Result[B]:
        if not self._blocks:
            raise ValueError("Empty context")
        if max_output_tokens is not None and max_output_tokens <= 0:
            raise ValueError("Expected a positive token limit")
        result, self._state = await self._client.generate(
            self._state, max_output_tokens
        )
        self._blocks.extend(result.blocks)
        return result

    async def run(
        self,
        bindings: ToolSet,
        *,
        max_steps: int = 8,
        max_output_tokens: int | None = None,
    ) -> RunResult[B]:
        """Resolve pending calls first. Each step permits one new generation."""
        from .tools import ToolDefinition

        self._check_idle()
        if not isinstance(max_steps, int) or max_steps <= 0:
            raise ValueError("Expected a positive step limit")
        if max_output_tokens is not None and max_output_tokens <= 0:
            raise ValueError("Expected a positive token limit")

        generations: list[Result[B]] = []
        definitions = {b.name: b for b in self._blocks if isinstance(b, ToolDefinition)}
        calls = self.pending_calls
        self._busy = True
        try:
            while True:
                manual: list[ToolCall] = []
                for call in calls:
                    result = await bindings.invoke(call, definitions.get(call.name))
                    if result is None:
                        manual.append(call)
                        continue
                    # The profile checks that this session accepts the result block.
                    self._append((cast(B, result),))
                if manual:
                    return RunResult("manual", tuple(manual), tuple(generations))
                if len(generations) >= max_steps:
                    return RunResult("limit", (), tuple(generations))
                generation = await self._generate(max_output_tokens)
                generations.append(generation)
                calls = generation.calls
                if not calls:
                    return RunResult("complete", (), tuple(generations))
        finally:
            self._busy = False
