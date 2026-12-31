import asyncio
import json
from typing import TYPE_CHECKING, assert_type

import httpx
import pytest

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.core import Instruction, Ledger, Text, Thinking
from llk_stack.llm_client.profiles.base import ChatProfile
from llk_stack.llm_client.profiles.qwen import Qwen38FlashNext
from llk_stack.llm_client.tools import (
    TOOL_BLOCKS,
    ToolBlocks,
    ToolCall,
    ToolDefinition,
    ToolExecutionError,
    ToolResult,
    ToolSet,
)

STOCK = ToolDefinition("stock", "Inventory", {"type": "object"}, {"type": "integer"})
PRICE = ToolDefinition("price", "Price", {"type": "object"})
USER = Text("user", "Check stock")


def client(handler):
    return ChatCompletion(
        base_url="http://test",
        model="test",
        api_key="test",
        profile=Qwen38FlashNext(),
        transport=httpx.MockTransport(handler),
    )


if TYPE_CHECKING:
    plain = ChatCompletion(base_url="", model="", api_key="")
    plain.session().append(STOCK)  # ty: ignore[invalid-argument-type]
    client(None).session().append(STOCK, USER)


def reply(finish="stop", **fields):
    return httpx.Response(
        200,
        json={
            "choices": [
                {"finish_reason": finish, "message": {"role": "assistant", **fields}}
            ]
        },
    )


def call(id, args):
    return {
        "type": "function",
        "id": id,
        "function": {"name": "stock", "arguments": args},
    }


def test_schema_and_arguments_are_snapshots():
    schema = {"type": "object", "properties": {"sku": {"type": "string"}}}
    definition = ToolDefinition("test", "Test", schema)
    schema["properties"].clear()
    definition.input_schema.clear()
    assert "sku" in definition.input_schema["properties"]
    args = {"items": ["A"]}
    request = ToolCall("1", "test", args)
    args["items"].clear()
    request.arguments.clear()
    assert request.arguments == {"items": ["A"]}


def test_manual_calls_replay_and_trim():
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        if len(requests) == 1:
            return reply(
                "tool_calls",
                reasoning="plan",
                tool_calls=[call("a", '{"sku":"A"}'), call("b", {"sku": "B"})],
            )
        return reply(content="done")

    async def run():
        async with client(handler) as chat:
            session = chat.session()
            session.append(Instruction("system", "brief"), STOCK, PRICE, USER)
            result = await session.generate()
            assert (
                result.calls
                == session.pending_calls
                == (
                    ToolCall("a", "stock", {"sku": "A"}),
                    ToolCall("b", "stock", {"sku": "B"}),
                )
            )
            assert result.text == ""
            assert result.blocks == (Thinking("plan"), *result.calls)
            assert [tool["function"]["name"] for tool in requests[0]["tools"]] == [
                "stock",
                "price",
            ]
            assert requests[0]["tools"][0] == {
                "type": "function",
                "function": {
                    "name": "stock",
                    "description": "Inventory",
                    "parameters": STOCK.input_schema,
                },
            }
            branch = session.fork()
            session.append(ToolResult("b", "5"))
            assert session.pending_calls == result.calls[:1]
            assert branch.pending_calls == result.calls
            snapshot = session.export()
            assert snapshot.compatible(chat.block_set)
            assert not snapshot.compatible(ChatProfile().block_set)
            restored = Ledger.from_bytes(snapshot.to_bytes(), extensions=TOOL_BLOCKS)
            assert_type(restored, Ledger[ToolBlocks])
            assert restored == snapshot
            for s in (session, chat.session(restored)):
                assert s.pending_calls == result.calls[:1]
                with pytest.raises(ValueError, match="pending"):
                    await s.generate()
                with pytest.raises(ValueError, match="resolved"):
                    s.append(ToolResult("b", "6"))
                s.append(ToolResult("a", "2"))
                assert not s.pending_calls
                assert (await s.generate()).text == "done"
            assert len(requests) == 3
            assert requests[1] == requests[2]
            assert requests[1]["tools"] == requests[0]["tools"]
            assert requests[1]["messages"][-3:] == [
                {
                    "role": "assistant",
                    "content": "",
                    "reasoning_content": "plan",
                    "tool_calls": [
                        call("a", '{"sku": "A"}'),
                        call("b", '{"sku": "B"}'),
                    ],
                },
                {"role": "tool", "tool_call_id": "b", "content": "5"},
                {"role": "tool", "tool_call_id": "a", "content": "2"},
            ]
            branch.trim(6)
            assert branch.pending_calls == result.calls[:1]
            branch.trim(1)
            branch.append(USER)
            await branch.generate()
            assert "tools" not in requests[-1]

    asyncio.run(run())


def test_split_assistant_and_invalid_transitions():
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return reply(content="ok")

    async def run():
        async with client(handler) as chat:
            s = chat.session()
            with pytest.raises(ValueError, match="Duplicate tool definition"):
                s.append(STOCK, STOCK)
            assert not s.blocks
            s.append(STOCK, USER)
            before = s.export()
            for invalid in (PRICE, ToolCall("x", "missing", {}), ToolResult("x", "?")):
                with pytest.raises(ValueError):
                    s.append(invalid)
                assert s.export() == before
            s.append(Thinking("plan"))
            s.append(Text("model", "checking"))
            s.append(ToolCall("a", "stock", {}))
            with pytest.raises(ValueError, match="Duplicate tool call"):
                s.append(ToolCall("a", "stock", {}))
            with pytest.raises(ValueError, match="pending"):
                s.append(USER)
            with pytest.raises(ValueError, match="resolved"):
                s.append(ToolResult("a", "ok"), ToolResult("a", "again"))
            s.append(ToolResult("a", "ok"))
            fresh = chat.session(s.export())
            await s.generate()
            await fresh.generate()
            assert requests[0] == requests[1]
            assert requests[0]["messages"][1]["content"] == "checking"
            assert requests[0]["messages"][1]["reasoning_content"] == "plan"

    asyncio.run(run())


@pytest.mark.parametrize("args", ["{", "[]", "null"])
def test_invalid_arguments_dont_commit(args):
    async def run():
        async with client(
            lambda request: reply("tool_calls", tool_calls=[call("a", args)])
        ) as chat:
            session = chat.session()
            session.append(STOCK, USER)
            before = session.export()
            with pytest.raises(ValueError):
                await session.generate()
            assert session.export() == before

    asyncio.run(run())


def test_run_mixed_calls_and_resume():
    requests = []

    def respond(request):
        requests.append(json.loads(request.content))
        if len(requests) == 1:
            price = call("p", "{}")
            price["function"]["name"] = "price"
            return reply("tool_calls", tool_calls=[price, call("s", '{"sku":"A"}')])
        return reply(content="In stock")

    async def scenario():
        async with client(respond) as backend:
            session = backend.session()
            session.append(STOCK, PRICE, USER)

            async def lookup(args):
                with pytest.raises(RuntimeError):
                    session.append(ToolResult("s", "wrong"))
                assert args == {"sku": "A"}
                return "12"

            bindings = ToolSet({"stock": lookup})
            run = await session.run(bindings, max_output_tokens=128)
            assert run.stop_reason == "manual"
            assert run.steps == 1
            assert (
                run.pending_calls
                == session.pending_calls
                == (ToolCall("p", "price", {}),)
            )
            assert session.blocks[-1] == ToolResult("s", "12")
            paused = await session.run(bindings)
            assert paused.steps == 0
            assert paused.pending_calls == run.pending_calls
            session.append(ToolResult("p", "$5"))
            resumed = await session.run(bindings)
            assert resumed.steps == 1
            assert resumed.stop_reason == "complete"
            assert resumed.generations[-1].text == "In stock"
            assert len(requests) == 2

    asyncio.run(scenario())


def test_run_auto_limit_and_continue():
    replies = iter(
        [reply("tool_calls", tool_calls=[call("a", "{}")]), reply(content="12")]
    )

    async def scenario():
        async with client(lambda _: next(replies)) as backend:
            session = backend.session()
            session.append(STOCK, USER)
            bindings = ToolSet({"stock": lambda args: "12"})
            with pytest.raises(ValueError):
                await session.run(bindings, max_steps=0)
            limited = await session.run(bindings, max_steps=1)
            assert limited.steps == 1
            assert limited.stop_reason == "limit"
            assert not session.pending_calls
            assert session.blocks[-1] == ToolResult("a", "12")
            assert (await session.run(bindings)).generations[-1].text == "12"

    asyncio.run(scenario())


def test_run_rejects_invalid_arguments_before_dispatch():
    seen = []

    async def scenario():
        async with client(lambda _: pytest.fail("unexpected generation")) as backend:
            session = backend.session()
            stock = ToolDefinition(
                "stock",
                "Inventory",
                {"required": ["sku"], "properties": {"sku": {"type": "string"}}},
            )
            session.append(stock, USER, ToolCall("a", "stock", {"sku": 1}))

            def lookup(args):
                seen.append(args)
                return "0"

            with pytest.raises(ToolExecutionError) as exc:
                await session.run(ToolSet({"stock": lookup}))
            assert not seen
            assert session.pending_calls == (exc.value.call,)

    asyncio.run(scenario())


def test_run_failure_preserves_success_and_allows_manual_recovery():
    async def scenario():
        async with client(lambda _: reply(content="done")) as backend:
            session = backend.session()
            session.append(
                STOCK,
                USER,
                ToolCall("a", "stock", {}),
                ToolCall("b", "stock", {"fail": True}),
            )

            def lookup(args):
                if args:
                    raise RuntimeError("timeout")
                return "12"

            with pytest.raises(ToolExecutionError) as exc:
                await session.run(ToolSet({"stock": lookup}))
            assert isinstance(exc.value.__cause__, RuntimeError)
            assert session.blocks[-1] == ToolResult("a", "12")
            assert session.pending_calls == (ToolCall("b", "stock", {"fail": True}),)
            session.append(ToolResult("b", "unavailable"))
            assert (await session.generate()).text == "done"

    asyncio.run(scenario())


def test_auto_continues_across_multiple_generations():
    replies = iter(
        [
            reply("tool_calls", tool_calls=[call("a", "{}")]),
            reply("tool_calls", tool_calls=[call("b", "{}")]),
            reply(content="done"),
        ]
    )

    async def scenario():
        async with client(lambda _: next(replies)) as backend:
            session = backend.session()
            session.append(STOCK, USER)
            run = await session.run(ToolSet({"stock": lambda args: "12"}), max_steps=3)
            assert run.stop_reason == "complete"
            assert run.steps == 3
            assert run.generations[-1].text == "done"
            assert [b.call_id for b in session.blocks if isinstance(b, ToolResult)] == [
                "a",
                "b",
            ]

    asyncio.run(scenario())
