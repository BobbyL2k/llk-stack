import asyncio
import json
from collections.abc import Sequence

import httpx
import pytest

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.core import (
    Block,
    Client,
    Instruction,
    Ledger,
    Result,
    Text,
    Usage,
)
from llk_stack.llm_client.profiles.base import ChatProfile


def client_for(handler):
    return ChatCompletion(
        base_url="http://test/v1/",
        model="local",
        api_key="test",
        transport=httpx.MockTransport(handler),
    )


def reply():
    return httpx.Response(
        200,
        json={
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "yes",
                        "reasoning": "internal",
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": 30,
                "completion_tokens": 9,
                "prompt_tokens_details": {"cached_tokens": 0},
                "completion_tokens_details": {"reasoning_tokens": 7},
            },
        },
    )


def test_round_trip_and_rewrite():
    start = Ledger((Instruction("system", "brief"), Text("user", 'λ "line"\n')))
    restored = Ledger.from_bytes(start.to_bytes())
    assert restored == start
    assert restored.replace(1, 2).blocks == start.blocks[:1]
    assert len(start.blocks) == 2
    for bad in [
        b"{}",
        b'{"version":1,"blocks":[{"kind":"text","source":"system","text":"invalid"}]}',
    ]:
        with pytest.raises(ValueError):
            Ledger.from_bytes(bad)


def test_live_blocks_and_trim_point():
    async def run():
        async with client_for(lambda request: reply()) as client:
            session = client.session()
            view = session.blocks
            session.append(Instruction("system", "brief"), Text("user", "one"))
            checkpoint = len(view)
            assert checkpoint == 2
            assert not hasattr(view, "append")
            assert not hasattr(view, "__setitem__")
            await session.generate()
            assert view[-1] == Text("model", "yes")
            branch = session.fork()
            session.append(Text("user", "two"), Text("user", "three"))
            assert len(view) == 5
            session.trim(checkpoint)
            assert tuple(view) == tuple(branch.blocks[:checkpoint])
            assert len(branch.blocks) == 3

    asyncio.run(run())


def test_incremental_fork_and_resume():
    calls = []
    converted = []

    def handler(request: httpx.Request):
        assert request.url.path == "/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer test"
        calls.append(json.loads(request.content))
        return reply()

    class CountingProfile(ChatProfile):
        def encode(self, block: Block) -> dict:
            converted.append(block)
            return super().encode(block)

    async def run():
        async with ChatCompletion(
            profile=CountingProfile(),
            base_url="http://test/",
            model="local",
            api_key="test",
            transport=httpx.MockTransport(handler),
        ) as client:
            session = client.session()
            session.append(Instruction("system", "brief"), Text("user", 'one "λ"'))
            result = await session.generate(max_output_tokens=100)
            assert result.usage == Usage(30, 9, 0, 7)
            assert result.text == "yes"
            snapshot = session.export()
            assert b"internal" not in snapshot.to_bytes()
            branch = session.fork()
            branch.append(Text("user", "two"))
            await branch.generate()
            assert converted == list(branch.export().blocks)
            branch.trim(2)
            assert branch.export().blocks == snapshot.blocks[:2]
            assert session.export() == snapshot
            session.append(Text("user", "alternative"))
            restored = client.session(session.export())
            await session.generate()
            await restored.generate()
            assert calls[2] == calls[3]
            await branch.generate()
            assert calls[4]["messages"] == calls[0]["messages"]
            assert calls[2]["messages"] == [
                *calls[1]["messages"][:-1],
                {"role": "user", "content": "alternative"},
            ]
            assert calls[0]["max_tokens"] == 100
            assert calls[1]["messages"] == [
                {"role": "system", "content": "brief"},
                {"role": "user", "content": 'one "λ"'},
                {"role": "assistant", "content": "yes"},
                {"role": "user", "content": "two"},
            ]

    asyncio.run(run())


def test_failure_does_not_mutate_session():
    responses = iter(
        [httpx.Response(503), httpx.Response(200, json={"choices": []}), reply()]
    )

    async def run():
        async with client_for(lambda request: next(responses)) as client:
            initial = Ledger((Text("user", "hi"),))
            session = client.session(initial)
            for error in (httpx.HTTPStatusError, ValueError):
                with pytest.raises(error):
                    await session.generate()
                assert session.export() == initial
            assert (await session.generate()).text == "yes"

    asyncio.run(run())


def test_cancel_and_retry():
    started = asyncio.Event()

    async def handler(request):
        if not started.is_set():
            started.set()
            await asyncio.Event().wait()
        return reply()

    async def run():
        async with client_for(handler) as client:
            session = client.session()
            session.append(Text("user", "hi"))
            pending = asyncio.create_task(session.generate())
            await asyncio.wait_for(started.wait(), timeout=2)
            with pytest.raises(RuntimeError):
                session.append(Text("user", "busy"))
            with pytest.raises(RuntimeError):
                session.fork()
            with pytest.raises(RuntimeError):
                session.trim(0)
            with pytest.raises(RuntimeError):
                await session.generate()
            pending.cancel()
            with pytest.raises(asyncio.CancelledError):
                await pending
            assert len(session.export().blocks) == 1
            assert (await session.generate()).text == "yes"

    asyncio.run(run())


def test_grouped_state_with_continuation():
    # The server retains previous turns. Locally we only need a cursor
    # and one combined string for all pending input blocks.
    type State = tuple[int, str]
    requests: list[State] = []

    class GroupedClient(Client[State]):
        def initial_state(self) -> State:
            return 0, ""

        def append(self, state: State, blocks: Sequence[Block]) -> State:
            cursor, pending = state
            return cursor, pending + "".join(b.text for b in blocks)

        def fork_state(self, state: State) -> State:
            return state

        async def generate(
            self, state: State, max_output_tokens: int | None
        ) -> tuple[Result, State]:
            requests.append(state)
            return Result((Text("model", "ok"),), "stop", Usage()), (state[0] + 1, "")

        async def aclose(self) -> None:
            pass

    async def run():
        async with GroupedClient() as client:
            session = client.session()
            session.append(Text("user", "a"))
            session.append(Text("user", "b"))
            await session.generate()
            branch = session.fork()
            branch.append(Text("user", "c"))
            await branch.generate()
            session.append(Text("user", "d"))
            await session.generate()
            assert requests == [(0, "ab"), (1, "c"), (1, "d")]
            assert branch.export().blocks[-2] == Text("user", "c")
            assert session.export().blocks[-2] == Text("user", "d")
            branch.trim(1)
            await branch.generate()
            assert requests[-1] == (0, "a")
            assert branch.export().blocks == (Text("user", "a"), Text("model", "ok"))

    asyncio.run(run())
