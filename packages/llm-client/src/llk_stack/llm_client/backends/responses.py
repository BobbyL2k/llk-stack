"""Non-streaming Responses transport over HTTP."""

import json
from collections.abc import Sequence
from dataclasses import dataclass, field

import httpx

from ..core import Block, BlockSet, Client, Result, Usage
from ..profiles.responses import (
    ResponseBlocks,
    ResponsesProfile,
    ResponsesState,
    _channels,
)
from ..tools import ToolCall, ToolDefinition, ToolResult


def _encode(value: dict) -> bytes:
    return json.dumps(value, ensure_ascii=False, allow_nan=False).encode()


@dataclass(frozen=True)
class ResponsesResult(Result[ResponseBlocks]):
    response_id: str | None = field(repr=False)
    reasoning_fields: tuple[str, ...]


class Responses(Client[ResponsesState, ResponseBlocks]):
    """Accept a server root or v1 base URL and keep ordered, pre-encoded input items."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str,
        profile: ResponsesProfile | None = None,
        timeout: float = 120,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        base = base_url.rstrip("/")
        self._url = base + ("" if base.endswith("/v1") else "/v1") + "/responses"
        self._profile = profile or ResponsesProfile()
        self._block_set = self._profile.block_set
        self._prefix = _encode(
            {
                **self._profile.request_options,
                "model": model,
                "store": self._profile.use_previous_response_id,
            }
        )[:-1]
        self._http = httpx.AsyncClient(
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=timeout,
            transport=transport,
            trust_env=False,
        )

    @property
    def block_set(self) -> BlockSet[ResponseBlocks]:
        return self._block_set

    async def aclose(self) -> None:
        await self._http.aclose()

    def initial_state(self) -> ResponsesState:
        return ResponsesState()

    def fork_state(self, state: ResponsesState) -> ResponsesState:
        return ResponsesState(
            items=state.items.copy(),
            tools=state.tools.copy(),
            defined=state.defined.copy(),
            call_ids=state.call_ids.copy(),
            pending=state.pending.copy(),
            previous_id=state.previous_id,
            sent=state.sent,
        )

    def append(
        self, state: ResponsesState, blocks: Sequence[Block | ResponseBlocks]
    ) -> ResponsesState:
        self.block_set.validate_types(blocks)
        self._profile.validate_append(state, blocks)
        items = []
        tools = {}
        for block in blocks:
            if isinstance(block, ToolDefinition):
                tool = self._profile.upfront_tool(block)
                if tool is not None:
                    tools[block.name] = _encode(tool)
                    continue
            items.append(
                _encode(self._profile.prepare_item(self._profile.encode(block)))
            )
        state.tools.update(tools)
        self._extend(state, items, blocks)
        return state

    @staticmethod
    def _extend(
        state: ResponsesState,
        items: list[bytes],
        blocks: Sequence[Block | ResponseBlocks],
    ) -> None:
        state.items.extend(items)
        for block in blocks:
            if isinstance(block, ToolDefinition):
                state.defined.add(block.name)
            elif isinstance(block, ToolCall):
                state.call_ids.add(block.id)
                state.pending.add(block.id)
            elif isinstance(block, ToolResult):
                state.pending.discard(block.call_id)

    def trim_state(
        self, state: ResponsesState, blocks: Sequence[Block | ResponseBlocks], n: int
    ) -> ResponsesState:
        # A trimmed branch must not reference server-side history containing the suffix.
        retained = blocks[:n]
        names = [
            b.name
            for b in retained
            if isinstance(b, ToolDefinition) and b.name in state.tools
        ]
        new = ResponsesState(tools={name: state.tools[name] for name in names})
        self._extend(new, state.items[: n - len(names)], retained)
        return new

    async def generate(
        self, state: ResponsesState, max_output_tokens: int | None
    ) -> tuple[ResponsesResult, ResponsesState]:
        self._profile.validate_generation(state)
        parts = [self._prefix]
        if max_output_tokens is not None:
            parts.append(
                b',"max_output_tokens":' + json.dumps(max_output_tokens).encode()
            )
        if state.previous_id:
            parts.append(
                b',"previous_response_id":' + json.dumps(state.previous_id).encode()
            )
        if state.tools:
            parts.extend((b',"tools":[', b",".join(state.tools.values()), b"]"))
        items = state.items[state.sent :] if state.sent else state.items
        parts.extend((b',"input":[', b",".join(items), b"]}"))
        response = await self._http.post(self._url, content=b"".join(parts))
        response.raise_for_status()
        result, output = _decode(response.json(), self._profile)
        self.block_set.validate_types(result.blocks)
        self._profile.validate_append(state, result.blocks)
        if self._profile.use_previous_response_id and not result.response_id:
            raise ValueError("Missing response ID for continuation")
        # Reuse the exact native items, including IDs, annotations and reasoning metadata.
        self._extend(state, output, result.blocks)
        if self._profile.use_previous_response_id:
            state.previous_id = result.response_id
            state.sent = len(state.items)
        return result, state


def _usage(data: dict) -> Usage:
    return Usage(
        data.get("input_tokens", data.get("prompt_tokens")),
        data.get("output_tokens", data.get("completion_tokens")),
        (
            data.get("input_tokens_details") or data.get("prompt_tokens_details") or {}
        ).get("cached_tokens"),
        (
            data.get("output_tokens_details")
            or data.get("completion_tokens_details")
            or {}
        ).get("reasoning_tokens"),
    )


def _decode(
    data: dict, profile: ResponsesProfile
) -> tuple[ResponsesResult, list[bytes]]:
    try:
        status = data["status"]
        if data.get("object", "response") != "response":
            raise ValueError("Expected a Responses object")
        if data.get("error") is not None or status not in ("completed", "incomplete"):
            raise ValueError("Responses request failed or is still in progress")
        items = data["output"]
        if not isinstance(items, list) or any(not isinstance(x, dict) for x in items):
            raise ValueError("Expected an ordered Responses output array")
        if status == "completed" and not items:
            raise ValueError("Completed response has no output items")
        rid = data.get("id")
        if rid is not None and (not isinstance(rid, str) or not rid.strip()):
            raise ValueError("Invalid response ID")
        finish = "stop"
        if status == "incomplete":
            reason = (data.get("incomplete_details") or {}).get("reason")
            finish = {
                "max_output_tokens": "length",
                "content_filter": "content_filter",
            }.get(reason, "incomplete")
        blocks = []
        channels = []
        for item in items:
            if item.get("status") not in (None, "completed") and not (
                status == "incomplete" and item.get("status") == "incomplete"
            ):
                raise ValueError("Incomplete output item")
            block = profile.decode(item)
            if isinstance(block, ToolCall):
                if status != "completed":
                    raise ValueError("Truncated tool call")
                if finish == "content_filter":
                    raise ValueError("Refusal cannot be combined with tool calls")
                finish = "tool_calls"
            if item.get("type") == "message" and any(
                p["type"] == "refusal" for p in item["content"]
            ):
                if finish == "tool_calls":
                    raise ValueError("Refusal cannot be combined with tool calls")
                finish = "content_filter"
            if item.get("type") == "reasoning":
                channels.extend(_channels(item))
            blocks.append(block)
        result = ResponsesResult(
            tuple(blocks),
            finish,
            _usage(data.get("usage") or {}),
            rid,
            tuple(dict.fromkeys(channels)),
        )
        return result, [_encode(profile.prepare_item(item)) for item in items]
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("Malformed Responses reply") from exc
