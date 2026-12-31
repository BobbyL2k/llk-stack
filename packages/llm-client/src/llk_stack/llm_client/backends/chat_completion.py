import json
from collections.abc import Sequence
from itertools import chain
from typing import Never, cast

import httpx

from ..core import Block, BlockSet, Client, ExtensionBlock, Result, Usage
from ..profiles._discovery import Catalog
from ..profiles.base import ChatProfile, ChatState
from ..tools import ToolCall, ToolDefinition, ToolReferenceResult, ToolResult


class ChatCompletion[B: ExtensionBlock = Never](Client[ChatState[B], B]):
    """OpenAI-compatible text endpoint. Accepts a server root or v1 base URL."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str,
        profile: ChatProfile[B] | None = None,
        timeout: float = 120,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        base = base_url.rstrip("/")
        self._url = base + ("" if base.endswith("/v1") else "/v1") + "/chat/completions"
        self._profile = profile if profile is not None else ChatProfile[B]()
        self._block_set = self._profile.block_set
        self._request_prefix = json.dumps(
            {"model": model, **self._profile.options()}
        ).encode()[:-1]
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
    def block_set(self) -> BlockSet[B]:
        return self._block_set

    async def aclose(self) -> None:
        await self._http.aclose()

    def initial_state(self) -> ChatState[B]:
        return ChatState()

    def append(self, state: ChatState[B], blocks: Sequence[Block | B]) -> ChatState[B]:
        if not blocks:
            return state
        self.block_set.validate_types(blocks)
        self._profile.validate_append(state, blocks)
        # Stage the batch before mutating any native state.
        deferred = self._profile.client_deferred
        staged = Catalog() if deferred else None
        tools = {}
        additions = []
        for block in blocks:
            if (
                isinstance(block, ToolDefinition)
                and staged is not None
                and block.name in deferred
            ):
                staged.register(block)
                continue
            if isinstance(block, ToolReferenceResult):
                if staged is None:
                    raise ValueError("Tool references require client-deferred tools")
                additions.append(cast(B, state.catalog.expand(block, staged)))
                continue
            declaration = self._profile.upfront_tool(block)
            if declaration is not None:
                name = declaration["function"]["name"]
                tools[name] = json.dumps(declaration, ensure_ascii=False).encode()
            else:
                additions.append(block)

        if additions:
            extend = state.trailing is not None and self._profile.joins(
                state.trailing, additions[0]
            )
            start = len(state.messages) - int(extend)
            batch = chain(state.tail if extend else (), additions)
            encoded = []
            tail = ()
            for tail, message in self._profile.messages(batch, at_start=start == 0):
                encoded.append(json.dumps(message, ensure_ascii=False).encode())
            state.messages[start:] = encoded
            state.tail = tail

        if staged is not None:
            state.catalog.commit(staged)
        state.tools.update(tools)
        for block in additions:
            if isinstance(block, ToolCall):
                state.call_ids.add(block.id)
                state.pending.add(block.id)
            elif isinstance(block, ToolResult):
                state.pending.discard(block.call_id)
        return state

    def fork_state(self, state: ChatState[B]) -> ChatState[B]:
        return ChatState(
            messages=state.messages.copy(),
            tail=state.tail,
            tools=state.tools.copy(),
            catalog=state.catalog.fork(),
            call_ids=state.call_ids.copy(),
            pending=state.pending.copy(),
        )

    def trim_state(
        self, state: ChatState[B], blocks: Sequence[Block | B], n: int
    ) -> ChatState[B]:
        if (
            state.tools
            or state.catalog.definitions
            or len(state.messages) != len(blocks)
        ):
            return super().trim_state(state, blocks, n)
        del state.messages[n:]
        state.tail = (blocks[n - 1],) if n else ()
        return state

    async def generate(
        self, state: ChatState[B], max_output_tokens: int | None
    ) -> tuple[Result[B], ChatState[B]]:
        self._profile.validate_generation(state)
        # Reuse encoded messages. This endpoint still needs the entire body.
        limit = (
            b""
            if max_output_tokens is None
            else b',"max_tokens":' + json.dumps(max_output_tokens).encode()
        )
        body = (
            self._request_prefix
            + limit
            + (
                b',"tools":[' + b",".join(state.tools.values()) + b"]"
                if state.tools
                else b""
            )
            + b',"messages":['
            + b",".join(state.messages)
            + b"]}"
        )
        response = await self._http.post(self._url, content=body)
        response.raise_for_status()
        result = _decode(response.json(), self._profile)
        return result, self.append(state, result.blocks)


def _decode[B: ExtensionBlock](data: dict, profile: ChatProfile[B]) -> Result[B]:
    try:
        choice = data["choices"][0]
        message = choice["message"]
        finish = choice["finish_reason"]
        content = message.get("content")
        if message.get("function_call"):
            raise ValueError("Legacy function_call is unsupported")
        if finish == "tool_calls" and not message.get("tool_calls"):
            raise ValueError("Missing tool calls")
        if finish == "length" and message.get("tool_calls"):
            raise ValueError("Truncated tool call")
        if message["role"] != "assistant" or not isinstance(finish, str):
            raise ValueError("Invalid assistant response")
        if content is None and (finish == "length" or message.get("tool_calls")):
            content = ""
        if not isinstance(content, str):
            raise TypeError("Expected text content")
        usage = data.get("usage") or {}
        return Result(
            profile.decode({**message, "content": content}),
            finish,
            Usage(
                usage.get("prompt_tokens"),
                usage.get("completion_tokens"),
                (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
                (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            ),
        )
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise ValueError("Malformed chat completion") from exc
