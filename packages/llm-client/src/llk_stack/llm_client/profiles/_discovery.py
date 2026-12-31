"""Client-side tool discovery shared by Chat Completions and Responses."""

import json
from collections.abc import Sequence
from dataclasses import dataclass, field

from ..core import Block, ExtensionBlock
from ..tools import ToolCall, ToolDefinition, ToolReferenceResult, ToolResult


@dataclass(slots=True)
class Catalog:
    definitions: dict[str, str] = field(default_factory=dict, repr=False)
    loaded: set[str] = field(default_factory=set)

    def fork(self) -> Catalog:
        return Catalog(self.definitions.copy(), self.loaded.copy())

    def validate(
        self, blocks: Sequence[Block | ExtensionBlock], deferred: frozenset[str]
    ) -> None:
        if not deferred:
            if any(isinstance(block, ToolReferenceResult) for block in blocks):
                raise ValueError("Tool references require client-deferred tools")
            return
        declared = set()
        loaded = set()
        for block in blocks:
            if isinstance(block, ToolDefinition) and block.name in deferred:
                declared.add(block.name)
            elif isinstance(block, ToolReferenceResult):
                for name in block.names:
                    if name not in declared and name not in self.definitions:
                        raise ValueError("Expected a declared client-deferred tool")
                loaded.update(block.names)
            elif (
                isinstance(block, ToolCall)
                and block.name in deferred
                and block.name not in loaded
                and block.name not in self.loaded
            ):
                raise ValueError("Deferred tool has not been loaded")

    def register(self, tool: ToolDefinition) -> None:
        self.definitions[tool.name] = json.dumps(
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.input_schema,
            },
            ensure_ascii=False,
            allow_nan=False,
        )

    def expand(self, result: ToolReferenceResult, staged: Catalog) -> ToolResult:
        parts = []
        for name in result.names:
            definition = staged.definitions.get(name) or self.definitions.get(name)
            if definition is None:
                raise ValueError("Expected a declared client-deferred tool")
            parts.append(definition)
        staged.loaded.update(result.names)
        return ToolResult(result.call_id, "[" + ", ".join(parts) + "]")

    def commit(self, staged: Catalog) -> None:
        self.definitions.update(staged.definitions)
        self.loaded.update(staged.loaded)
