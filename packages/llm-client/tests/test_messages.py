"""Exercise Messages through the public session, ledger and tool APIs."""

import asyncio
import json
from typing import TYPE_CHECKING, assert_type

import httpx
import pytest

from llk_stack.llm_client.backends.messages import Messages, MessagesResult
from llk_stack.llm_client.core import Instruction, Ledger, Text, Thinking, Usage
from llk_stack.llm_client.profiles.messages import (
    MessageBlocks,
    MessagesProfile,
    ThinkingPart,
    ToolReferenceResult,
)
from llk_stack.llm_client.profiles.responses import ResponsesProfile
from llk_stack.llm_client.tools import (
    TOOL_BLOCKS,
    ToolCall,
    ToolDefinition,
    ToolResult,
    ToolSet,
)

FIND = ToolDefinition("find", "Search inventory.", {"type": "object"})
STOCK = ToolDefinition("stock", "Check stock.", {"type": "object", "required": ["sku"]})
PRICE = ToolDefinition("price", "Check price.", {"type": "object"})
USER = Text("user", "Check inventory.")
DEFER = MessagesProfile(deferred_tools=frozenset({"stock", "price"}))
CALL = ToolCall("lookup", "find", {})
REF = ToolReferenceResult(CALL.id, ("stock",))
EXTENSIONS = (*TOOL_BLOCKS, ThinkingPart, ToolReferenceResult)


def text(value):
    return {"type": "text", "text": value}


def call(name="find", id="lookup", **args):
    return {"type": "tool_use", "id": id, "name": name, "input": args}


def reply(*parts, stop="end_turn", **extra):
    return httpx.Response(
        200,
        json={
            "type": "message",
            "id": "msg_example",
            "role": "assistant",
            "content": list(parts),
            "stop_reason": stop,
            **extra,
        },
    )


def client(server, profile=None, *, base="https://example.invalid", **options):
    def handle(request):
        assert request.method == "POST"
        assert (
            request.url.path
            == ("/anthropic" if "/anthropic" in base else "") + "/v1/messages"
        )
        assert request.headers["x-api-key"] == "test-only"
        assert request.headers["anthropic-version"] == options.get(
            "anthropic_version", "2023-06-01"
        )
        assert request.headers["content-type"] == "application/json"
        assert "authorization" not in request.headers
        body = json.loads(request.content)
        assert body["model"] == "test"
        assert not {"input", "store", "stream", "max_output_tokens"} & body.keys()
        return server(body)

    return Messages(
        base_url=base,
        api_key="test-only",
        model="test",
        profile=profile,
        transport=httpx.MockTransport(handle),
        **options,
    )


if TYPE_CHECKING:
    from llk_stack.llm_client.backends.responses import Responses
    from llk_stack.llm_client.core import ExtensionBlock

    instance = Messages(base_url="", model="", api_key="")
    assert_type(instance.session().export(), Ledger[MessageBlocks])
    instance.session().append(ExtensionBlock())  # ty: ignore[invalid-argument-type]
    instance.session().append(REF)
    other = Responses(base_url="", model="", api_key="")
    other.session().append(REF)  # ty: ignore[invalid-argument-type]


@pytest.mark.parametrize(
    "suffix", ["", "/", "/v1", "/v1/", "/anthropic", "/anthropic/v1"]
)
def test_native_messages_and_normalized_usage(suffix):
    sent = []

    def server(body):
        sent.append(body)
        return reply(
            {"type": "thinking", "thinking": "private trace", "signature": ""},
            text("12"),
            text(" units"),
            stop="stop_sequence",
            stop_sequence="END",
            usage={
                "input_tokens": 9,
                "cache_read_input_tokens": 200,
                "cache_creation_input_tokens": 30,
                "output_tokens": 17,
            },
        )

    async def run():
        async with client(
            server,
            MessagesProfile(request_options={"temperature": 0}),
            base="https://example.invalid" + suffix,
            max_tokens=333,
            anthropic_version="2023-06-01",
        ) as api:
            s = api.session()
            s.append(
                Instruction("system", "One."),
                STOCK,
                Instruction("system", "Two."),
                USER,
            )
            s.append(Text("user", "A-100"))
            result = await s.generate()
            assert isinstance(result, MessagesResult)
            assert result.usage == Usage(239, 17, 200)
            assert result.cache_creation_input_tokens == 30
            assert result.text == "12 units" and result.finish_reason == "stop"
            assert result.message_id == "msg_example" and result.stop_sequence == "END"
            assert result.reasoning_fields == ("thinking",)
            assert result.blocks[0] == Thinking("private trace")
            assert "private trace" not in repr(result)
            s.append(Text("user", "Again."), Instruction("system", "Later"))
            await s.generate(max_output_tokens=22)
            assert sent[0] == {
                "model": "test",
                "temperature": 0,
                "max_tokens": 333,
                "system": [text("One."), text("Two.")],
                "tools": [
                    {
                        "name": "stock",
                        "description": STOCK.description,
                        "input_schema": STOCK.input_schema,
                    }
                ],
                "messages": [
                    {"role": "user", "content": [text(USER.text), text("A-100")]}
                ],
            }
            assert sent[1]["max_tokens"] == 22
            assert sent[1]["system"] == sent[0]["system"]
            assert sent[1]["messages"][-1] == {
                "role": "system",
                "content": [text("Later")],
            }
            assert sent[1]["messages"][1]["content"][1:] == [text("12"), text(" units")]

    asyncio.run(run())


@pytest.mark.parametrize("late", [False, True])
def test_reference_round_trip_replay_fork_and_trim(late):
    signed = {"type": "thinking", "thinking": "private", "signature": "proof"}
    redacted = {"type": "redacted_thinking", "data": "opaque"}
    parts = [signed, text("Checking."), redacted, call()]
    sent = []

    def server(body):
        sent.append(body)
        if len(sent) == 1:
            return reply(*parts, stop="tool_use")
        if body["messages"][-1]["content"][0]["tool_use_id"] == "lookup":
            return reply(call("stock", "s", sku="A-100"), stop="tool_use")
        return reply(text("12"))

    async def run():
        async with client(server, DEFER) as api:
            session = api.session()
            session.append(FIND)
            if not late:
                session.append(STOCK, PRICE)
            session.append(USER)
            first = await session.generate()
            assert first.calls == (CALL,) == session.pending_calls
            assert first.text == "Checking."
            assert "private" not in repr(first) and "opaque" not in repr(first)
            assert first.reasoning_fields == ("thinking", "redacted_thinking")
            fork = session.fork()
            if late:
                fork.append(STOCK, PRICE)
            n = len(fork.blocks)
            result = ToolReferenceResult(CALL.id, ["price", "stock"])
            fork.append(result)
            assert not fork.pending_calls and session.pending_calls == (CALL,)
            snapshot = fork.export()
            assert not snapshot.compatible(ResponsesProfile().block_set)
            assert not snapshot.compatible(MessagesProfile().block_set)
            assert snapshot.compatible(api.block_set)
            restored = Ledger.from_bytes(snapshot.to_bytes(), extensions=EXTENSIONS)
            assert restored == snapshot
            replay = api.session(restored.for_target(api.block_set))
            for branch in (fork, replay):
                run = await branch.run(
                    ToolSet({"stock": lambda args: "12"}), max_steps=2
                )
                assert run.steps == 2 and run.stop_reason == "complete"
                assert run.generations[-1].text == "12"
                assert not branch.pending_calls
            assert sent[1:3] == sent[3:5]
            assert sent[0]["tools"] == (
                sent[1]["tools"][:1] if late else sent[1]["tools"]
            )
            assert "defer_loading" not in sent[1]["tools"][0]
            assert all(t["defer_loading"] for t in sent[1]["tools"][1:])
            assert sent[1]["messages"][1] == {"role": "assistant", "content": parts}
            assert sent[1]["messages"][2] == {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": CALL.id,
                        "content": [
                            {"type": "tool_reference", "tool_name": "price"},
                            {"type": "tool_reference", "tool_name": "stock"},
                        ],
                    }
                ],
            }
            assert sent[2]["messages"][-1]["content"] == [
                {"type": "tool_result", "tool_use_id": "s", "content": "12"}
            ]
            fork.trim(n)
            assert fork.pending_calls == (CALL,)
            with pytest.raises(ValueError, match="not been loaded"):
                fork.append(
                    ToolResult(CALL.id, "no results"), ToolCall("s", "stock", {})
                )
            assert fork.pending_calls == (CALL,)
            fork.append(result)
            await fork.generate()
            assert sent[-1] == sent[1]
            with pytest.raises(ValueError, match="pending"):
                await session.generate()

    asyncio.run(run())


def test_parallel_results_are_one_user_turn_and_must_precede_text():
    sent = []

    def server(body):
        sent.append(body)
        return reply(text("Done"))

    async def run():
        async with client(server) as api:
            s = api.session()
            s.append(
                FIND,
                PRICE,
                USER,
                CALL,
                Text("model", "Also"),
                ToolCall("p", "price", {}),
            )
            s.append(ToolResult("p", "4"))
            for block in (
                USER,
                Text("model", "Interrupt"),
                ToolCall("id", "price", {}),
            ):
                with pytest.raises(ValueError, match="pending"):
                    s.append(block)
            with pytest.raises(ValueError, match="pending"):
                await s.generate()
            s.append(ToolResult(CALL.id, "OK"), Text("user", "Summarize."))
            await s.generate()
            assert len(sent) == 1 and len(sent[0]["messages"]) == 3
            assert sent[0]["messages"][1]["content"] == [
                call(),
                text("Also"),
                call("price", "p"),
            ]
            assert sent[0]["messages"][2]["content"] == [
                {"type": "tool_result", "tool_use_id": "p", "content": "4"},
                {"type": "tool_result", "tool_use_id": CALL.id, "content": "OK"},
                text("Summarize."),
            ]

    asyncio.run(run())


@pytest.mark.parametrize(
    "bad",
    [
        (USER, FIND, FIND),
        (USER, CALL),
        (FIND, USER, CALL, CALL),
        (USER, REF),
        (FIND, USER, CALL, REF),
        (FIND, USER, CALL, ToolReferenceResult(CALL.id, ("find",))),
        (FIND, STOCK, USER, CALL, REF, REF),
        (STOCK, USER, ToolCall("x", "stock", {})),
        (Instruction("developer", "x"),),
        (USER, Instruction("system", "Later"), USER),
        (Text("model", "first"),),
        (USER, Text("model", "x"), Instruction("system", "after assistant")),
    ],
)
def test_invalid_history_is_rejected_before_mutation(bad):
    async def run():
        async with client(lambda body: pytest.fail("unexpected request"), DEFER) as api:
            assert not Ledger(bad).compatible(api.block_set)
            s = api.session()
            with pytest.raises(ValueError):
                s.append(*bad)
            assert not s.blocks
            s.append(FIND, STOCK, USER, CALL, REF)
            assert s.compatible(api.block_set)

    asyncio.run(run())


@pytest.mark.parametrize("names", [(), "stock", [""], ["price", "price"], [None]])
def test_reference_requires_nonempty_unique_names(names):
    with pytest.raises(ValueError):
        ToolReferenceResult("id", names)


@pytest.mark.parametrize(
    "key", ["model", "messages", "tools", "system", "max_tokens", "stream"]
)
def test_reserved_fields(key):
    with pytest.raises(ValueError):
        MessagesProfile(request_options={key: True})


def test_incomplete_history_cannot_generate():
    async def run():
        async with client(lambda body: pytest.fail("unexpected request")) as api:
            s = api.session()
            s.append(Instruction("system", "Test"), FIND)
            for additions in [(), (USER, Thinking("step")), (Text("model", "Done"),)]:
                s.append(*additions)
                assert s.compatible(api.block_set)
                with pytest.raises(ValueError, match="user turn"):
                    await s.generate()

    asyncio.run(run())


@pytest.mark.parametrize(
    "bad",
    [
        reply(call(), stop="max_tokens"),
        reply(call()),
        reply(text("no call"), stop="tool_use"),
        reply(call("stock"), stop="tool_use"),
        reply(call(), call(), stop="tool_use"),
        reply(
            {"type": "tool_use", "id": "x", "name": "find", "input": "{}"},
            stop="tool_use",
        ),
        reply({"type": "server_tool_use"}),
        reply({"type": "thinking", "signature": 1, "thinking": "x"}),
        reply({"type": "redacted_thinking", "data": ""}),
        reply(text("x"), role="user"),
        reply(text("x"), stop="unknown"),
        reply(text("x"), id=42),
        reply(text("x"), stop_sequence=[]),
        httpx.Response(
            200,
            json={
                "type": "message",
                "role": "assistant",
                "content": {},
                "stop_reason": "end_turn",
            },
        ),
        reply(text("x"), error={"message": "failed"}),
        httpx.Response(400, json={"type": "error"}),
        httpx.Response(200, json={"content": []}),
    ],
)
def test_malformed_reply_cannot_trigger_execution_or_pollute_a_retry(bad):
    sent = []

    def server(body):
        sent.append(body)
        return bad if len(sent) == 1 else reply(text("OK"))

    async def run():
        async with client(server, DEFER) as api:
            s = api.session()
            s.append(FIND, STOCK, USER)
            before = s.export()

            def handler(args):
                pytest.fail("unexpected execution")

            with pytest.raises((ValueError, httpx.HTTPStatusError)):
                await s.run(ToolSet({"find": handler, "stock": handler}))
            assert s.export() == before and not s.pending_calls
            assert (await s.generate()).text == "OK"
            assert sent[0] == sent[1]

    asyncio.run(run())


def test_empty_end_turn_keeps_reported_reason_and_thinking_usage():
    def server(body):
        return reply(
            usage={
                "input_tokens": 17,
                "output_tokens": 24,
                "output_tokens_details": {"thinking_tokens": 24},
            }
        )

    async def run():
        async with client(server) as api:
            session = api.session()
            session.append(USER)
            answer = await session.generate(max_output_tokens=24)
            assert answer.finish_reason == "stop"
            assert not answer.blocks and not answer.text and not answer.calls
            assert answer.usage == Usage(17, 24, None, 24)
            assert session.export().blocks == (USER,)

    asyncio.run(run())


def test_late_tool_policy_is_explicit_and_can_handle_unknown_names():
    sent = []

    def server(body):
        sent.append(body)
        return reply(call("stock", "s", sku="A-100"), stop="tool_use")

    async def run():
        history = Ledger((FIND, USER, CALL, STOCK))
        assert not history.compatible(MessagesProfile().block_set)
        for mode in ("defer", "eager"):
            async with client(server, MessagesProfile(late_tools=mode)) as api:
                session = api.session(history.for_target(api.block_set))
                branch = session.fork()
                if mode == "defer":
                    with pytest.raises(ValueError, match="not been loaded"):
                        branch.append(
                            ToolResult(CALL.id, "Found"), ToolCall("s", "stock", {})
                        )
                    branch.append(REF)
                else:
                    with pytest.raises(ValueError, match="declared deferred"):
                        branch.append(REF)
                    branch.append(ToolResult(CALL.id, "Found"))
                assert (await branch.generate()).calls[0].name == STOCK.name
                assert session.pending_calls == (CALL,)
                assert sent[-1]["tools"][1].get("defer_loading", False) == (
                    mode == "defer"
                )
                branch.trim(3)
                assert branch.pending_calls == (CALL,)
                with pytest.raises(ValueError, match="declared deferred"):
                    branch.append(REF)

    asyncio.run(run())


def test_incremental_encoding_and_atomic_batch():
    encoded = []

    class Tracking(MessagesProfile):
        def encode(self, block):
            encoded.append(block)
            return super().encode(block)

        def tool(self, block, *, late=False):
            encoded.append(block)
            if block == PRICE:
                raise ValueError("bad input")
            return super().tool(block, late=late)

    sent = []

    def server(body):
        sent.append(body)
        return reply(text("OK"))

    async def run():
        async with client(server, Tracking(late_tools="eager")) as api:
            s = api.session()
            s.append(USER)
            with pytest.raises(ValueError, match="bad input"):
                s.append(FIND, PRICE)
            await s.generate()
            fork = s.fork()
            fork.append(Text("user", "Again"))
            await fork.generate()
            assert encoded == [USER, FIND, PRICE, Text("user", "Again")]
            assert all("tools" not in r for r in sent)
            assert sent[0]["messages"] == sent[1]["messages"][:1]

    asyncio.run(run())
