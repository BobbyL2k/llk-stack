import json
from collections.abc import Sequence
from itertools import chain

import httpx

from ..core import Block, Client, Result, Usage
from ..profiles.base import ChatProfile, ChatState


class ChatCompletion(Client[ChatState]):
    """OpenAI-compatible text endpoint. Accepts a server root or v1 base URL."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str,
        profile: ChatProfile | None = None,
        timeout: float = 120,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        base = base_url.rstrip("/")
        self._url = base + ("" if base.endswith("/v1") else "/v1") + "/chat/completions"
        self._profile = profile if profile is not None else ChatProfile()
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

    async def aclose(self) -> None:
        await self._http.aclose()

    def initial_state(self) -> ChatState:
        return ChatState()

    def append(self, state: ChatState, blocks: Sequence[Block]) -> ChatState:
        if not blocks:
            return state
        self._profile.validate_append(state, blocks)
        # Re-render only an unfinished final message and the new batch.
        tail = () if state.trailing is None else (state.trailing,)
        start = len(state.messages) - len(tail)
        messages = self._profile.messages(chain(tail, blocks), at_start=start == 0)
        encoded = [json.dumps(m, ensure_ascii=False).encode() for m in messages]
        trailing = blocks[-1] if self._profile.can_extend(blocks[-1]) else None
        state.messages[start:] = encoded
        state.trailing = trailing
        return state

    def fork_state(self, state: ChatState) -> ChatState:
        return ChatState(state.messages.copy(), state.trailing)

    def trim_state(
        self, state: ChatState, blocks: Sequence[Block], n: int
    ) -> ChatState:
        if len(state.messages) != len(blocks):
            return super().trim_state(state, blocks, n)
        trailing = (
            blocks[n - 1] if n and self._profile.can_extend(blocks[n - 1]) else None
        )
        del state.messages[n:]
        state.trailing = trailing
        return state

    async def generate(
        self, state: ChatState, max_output_tokens: int | None
    ) -> tuple[Result, ChatState]:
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
            + b',"messages":['
            + b",".join(state.messages)
            + b"]}"
        )
        response = await self._http.post(self._url, content=body)
        response.raise_for_status()
        result = _decode(response.json(), self._profile)
        return result, self.append(state, result.blocks)


def _decode(data: dict, profile: ChatProfile) -> Result:
    try:
        choice = data["choices"][0]
        message = choice["message"]
        finish = choice["finish_reason"]
        content = message.get("content")
        if message.get("tool_calls") or message.get("function_call"):
            raise ValueError("Tool calls are unsupported by this text backend")
        if message["role"] != "assistant" or not isinstance(finish, str):
            raise ValueError("Invalid assistant response")
        if content is None and finish == "length":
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
