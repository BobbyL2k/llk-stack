"""Non-streaming Messages transport with incrementally encoded content arrays."""

import json
from collections.abc import Sequence
from dataclasses import dataclass, field

import httpx

from ..core import Block, BlockSet, Client, Instruction, Result, Usage
from ..profiles.messages import (
    MessageBlocks,
    MessagesProfile,
    MessagesState,
    ToolReferenceResult,
)
from ..tools import ToolCall, ToolDefinition, ToolReply


def _encode(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, allow_nan=False).encode()


@dataclass(frozen=True)
class MessagesResult(Result[MessageBlocks]):
    message_id: str | None = field(repr=False)
    reasoning_fields: tuple[str, ...]
    stop_reason: str
    stop_sequence: str | None
    cache_creation_input_tokens: int | None


class Messages(Client[MessagesState, MessageBlocks]):
    """Accept a server root or v1 base URL. Replay full history on each call."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str,
        profile: MessagesProfile | None = None,
        max_tokens: int = 2048,
        anthropic_version: str = "2023-06-01",
        timeout: float = 120,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        if type(max_tokens) is not int or max_tokens <= 0:
            raise ValueError("Expected a positive token limit")
        base = base_url.rstrip("/")
        self._url = base + ("" if base.endswith("/v1") else "/v1") + "/messages"
        self._profile = profile or MessagesProfile()
        self._block_set = self._profile.block_set
        self._max_tokens = max_tokens
        self._prefix = _encode({**self._profile.request_options, "model": model})[:-1]
        self._http = httpx.AsyncClient(
            headers={
                "x-api-key": api_key,
                "anthropic-version": anthropic_version,
                "Content-Type": "application/json",
            },
            timeout=timeout,
            transport=transport,
            trust_env=False,
        )

    @property
    def block_set(self) -> BlockSet[MessageBlocks]:
        return self._block_set

    async def aclose(self) -> None:
        await self._http.aclose()

    def initial_state(self) -> MessagesState:
        return MessagesState()

    def fork_state(self, state: MessagesState) -> MessagesState:
        return MessagesState(
            system=state.system.copy(),
            tools=state.tools.copy(),
            messages=state.messages.copy(),
            last_role=state.last_role,
            call_ids=state.call_ids.copy(),
            pending=state.pending.copy(),
            deferred=state.deferred.copy(),
            loaded=state.loaded.copy(),
        )

    def append(
        self, state: MessagesState, blocks: Sequence[Block | MessageBlocks]
    ) -> MessagesState:
        return self._append(state, blocks)

    def _append(
        self,
        state: MessagesState,
        blocks: Sequence[Block | MessageBlocks],
        native: list[dict] | None = None,
    ) -> MessagesState:
        self.block_set.validate_types(blocks)
        self._profile.validate_append(state, blocks)
        # Leave the last content array open. Appending a part never rebuilds the turn.
        system, tools, messages = [], {}, []
        deferred = set()
        last = state.last_role
        for i, block in enumerate(blocks):
            if isinstance(block, ToolDefinition):
                tool = self._profile.tool(block, late=last is not None)
                tools[block.name] = _encode(tool)
                if tool.get("defer_loading") is True:
                    deferred.add(block.name)
                continue
            part = _encode(
                native[i] if native is not None else self._profile.encode(block)
            )
            if (
                isinstance(block, Instruction)
                and last is None
                and block.source == "system"
            ):
                system.append(part)
            else:
                role = self._profile.role(block)
                if last == role:
                    messages.append(b",")
                else:
                    if last is not None:
                        messages.append(b"]},")
                    messages.append(b'{"role":' + _encode(role) + b',"content":[')
                messages.append(part)
                last = role

        state.system.extend(system)
        state.tools.update(tools)
        state.deferred.update(deferred)
        state.messages.extend(messages)
        state.last_role = last
        for block in blocks:
            if isinstance(block, ToolCall):
                state.call_ids.add(block.id)
                state.pending.add(block.id)
            elif isinstance(block, ToolReply):
                state.pending.discard(block.call_id)
                if isinstance(block, ToolReferenceResult):
                    state.loaded.update(block.names)
        return state

    async def generate(
        self, state: MessagesState, max_output_tokens: int | None
    ) -> tuple[MessagesResult, MessagesState]:
        self._profile.validate_generation(state)
        limit = self._max_tokens if max_output_tokens is None else max_output_tokens
        if type(limit) is not int or limit <= 0:
            raise ValueError("Expected a positive token limit")
        parts = [self._prefix, b',"max_tokens":', _encode(limit)]
        if state.system:
            parts.extend((b',"system":[', b",".join(state.system), b"]"))
        if state.tools:
            parts.extend((b',"tools":[', b",".join(state.tools.values()), b"]"))
        parts.append(b',"messages":[')
        parts.extend(state.messages)
        parts.append(b"]}]}")
        response = await self._http.post(self._url, content=b"".join(parts))
        response.raise_for_status()
        data = response.json()
        result = _decode(data, self._profile)
        # Keep signatures and provider metadata intact during native replay.
        return result, self._append(state, result.blocks, data["content"])


def _count(value: object) -> int | None:
    return value if type(value) is int and value >= 0 else None


def _usage(data: dict) -> Usage:
    # Messages reports uncached inputs, cache reads and cache writes separately.
    fresh = _count(data.get("input_tokens"))
    read = _count(data.get("cache_read_input_tokens", 0))
    written = _count(data.get("cache_creation_input_tokens", 0))
    total = None
    if fresh is not None and read is not None and written is not None:
        total = fresh + read + written
    details = data.get("output_tokens_details") or {}
    return Usage(
        total,
        _count(data.get("output_tokens")),
        _count(data.get("cache_read_input_tokens")),
        _count(details.get("thinking_tokens", data.get("reasoning_tokens"))),
    )


def _decode(data: dict, profile: MessagesProfile) -> MessagesResult:
    try:
        if (
            data["type"] != "message"
            or data["role"] != "assistant"
            or data.get("error") is not None
        ):
            raise ValueError("Expected an assistant message")
        items = data["content"]
        stop = data["stop_reason"]
        finish = {
            "end_turn": "stop",
            "stop_sequence": "stop",
            "max_tokens": "length",
            "model_context_window_exceeded": "length",
            "tool_use": "tool_calls",
            "refusal": "content_filter",
            "pause_turn": "pause_turn",
        }[stop]
        # A valid end_turn can contain no blocks. Keep its reported stop reason,
        # even when the upstream has spent the entire budget on hidden tokens.
        if not isinstance(items, list):
            raise TypeError("Expected Messages content blocks")
        message_id, sequence = data.get("id"), data.get("stop_sequence")
        if message_id is not None and (
            not isinstance(message_id, str) or not message_id.strip()
        ):
            raise ValueError("Invalid Messages ID")
        if sequence is not None and not isinstance(sequence, str):
            raise ValueError("Invalid stop sequence")
        blocks = tuple(profile.decode(item) for item in items)
        if any(isinstance(b, ToolCall) for b in blocks) != (stop == "tool_use"):
            raise ValueError("Incomplete tool call or inconsistent stop reason")
        channels = dict.fromkeys(
            item["type"]
            for item in items
            if item["type"] == "redacted_thinking"
            or (
                item["type"] == "thinking"
                and (item["thinking"].strip() or item.get("signature"))
            )
        )
        usage = data.get("usage") or {}
        return MessagesResult(
            blocks,
            finish,
            _usage(usage),
            message_id,
            tuple(channels),
            stop,
            sequence,
            _count(usage.get("cache_creation_input_tokens")),
        )
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("Malformed Messages reply") from exc
