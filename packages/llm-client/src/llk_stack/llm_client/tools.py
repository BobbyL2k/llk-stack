"""Shared tool blocks. Schemas and arguments are copied at the JSON boundary."""

import json
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import ClassVar

from .core import ExtensionBlock


def _required(value: str, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Expected nonempty {field}")


def _object(value: dict) -> str:
    if not isinstance(value, dict):
        raise TypeError("Expected a JSON object")
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


@dataclass(frozen=True, slots=True, init=False)
class ToolDefinition(ExtensionBlock):
    kind: ClassVar[str] = "tool_definition"
    source: ClassVar[str] = "harness"
    name: str
    description: str
    _input: str
    _output: str | None

    def __init__(
        self,
        name: str,
        description: str,
        input_schema: dict,
        output_schema: dict | None = None,
    ):
        _required(name, "tool name")
        _required(description, "description")
        object.__setattr__(self, "name", name)
        object.__setattr__(self, "description", description)
        object.__setattr__(self, "_input", _object(input_schema))
        object.__setattr__(
            self, "_output", None if output_schema is None else _object(output_schema)
        )

    @property
    def input_schema(self) -> dict:
        return json.loads(self._input)

    @property
    def output_schema(self) -> dict | None:
        return None if self._output is None else json.loads(self._output)

    def to_fields(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
        }


@dataclass(frozen=True, slots=True, init=False)
class ToolCall(ExtensionBlock):
    kind: ClassVar[str] = "tool_call"
    source: ClassVar[str] = "model"
    id: str
    name: str
    arguments_json: str

    def __init__(self, id: str, name: str, arguments: dict):
        _required(id, "tool call ID")
        _required(name, "tool name")
        object.__setattr__(self, "id", id)
        object.__setattr__(self, "name", name)
        object.__setattr__(self, "arguments_json", _object(arguments))

    @property
    def arguments(self) -> dict:
        return json.loads(self.arguments_json)

    def to_fields(self) -> dict:
        return {"id": self.id, "name": self.name, "arguments": self.arguments}


@dataclass(frozen=True, slots=True)
class ToolReply(ExtensionBlock):
    """Common call link for plain text and structured replies."""

    source: ClassVar[str] = "tool"
    call_id: str

    def __post_init__(self):
        _required(self.call_id, "tool call ID")


@dataclass(frozen=True, slots=True)
class ToolResult(ToolReply):
    kind: ClassVar[str] = "tool_result"
    content: str

    def __post_init__(self):
        ToolReply.__post_init__(self)
        if not isinstance(self.content, str):
            raise TypeError("Expected text tool result")


@dataclass(frozen=True, slots=True, init=False)
class ToolReferenceResult(ToolReply):
    """Answer a discovery call with references to previously declared tools."""

    # Preserve the original serialized kind for existing Messages ledgers.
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


type ToolBlocks = ToolDefinition | ToolCall | ToolResult | ToolReferenceResult
TOOL_BLOCKS = (ToolDefinition, ToolCall, ToolResult, ToolReferenceResult)


type Handler = Callable[[dict], str | Awaitable[str]]


class ToolExecutionError(Exception):
    """The call is still pending. Check for side effects before retrying."""

    def __init__(self, call: ToolCall):
        self.call = call
        super().__init__(f"Failed to fulfill {call.name} ({call.id})")


class ToolSet:
    """Application-owned handlers. No bindings are stored in the ledger."""

    def __init__(self, handlers: Mapping[str, Handler]):
        self._handlers = dict(handlers)

    async def invoke(
        self, call: ToolCall, definition: ToolDefinition | None
    ) -> ToolResult | None:
        if definition is None or definition.name != call.name:
            raise ValueError(f"Undeclared tool {call.name}")
        handler = self._handlers.get(call.name)
        if handler is None:
            return None

        from jsonschema import Draft202012Validator
        from referencing import Registry

        try:
            args = call.arguments
            schema = definition.input_schema
            Draft202012Validator.check_schema(schema)
            Draft202012Validator(schema, registry=Registry()).validate(args)
            content = handler(args)
            if not isinstance(content, str):
                content = await content
            return ToolResult(call.id, content)
        except Exception as exc:
            raise ToolExecutionError(call) from exc
