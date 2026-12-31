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
    ToolResult,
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
