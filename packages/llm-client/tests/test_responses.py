"""Exercise Responses through the public ledger and session API with HTTPX."""

import asyncio
import json
from typing import TYPE_CHECKING, assert_type

import httpx
import pytest

from llk_stack.llm_client.backends.responses import Responses, ResponsesResult
from llk_stack.llm_client.core import Instruction, Ledger, Text, Thinking, Usage
from llk_stack.llm_client.profiles.qwen import Qwen38FlashNext
from llk_stack.llm_client.profiles.responses import (
    ReasoningItem,
    ResponseBlocks,
    ResponsesProfile,
)
from llk_stack.llm_client.tools import (
    TOOL_BLOCKS,
    ToolCall,
    ToolDefinition,
    ToolResult,
    ToolSet,
)

STOCK = ToolDefinition(
    "stock",
    "Read stock.",
    {"type": "object", "properties": {"sku": {"type": "string"}}},
)
PRICE = ToolDefinition("price", "Read price.", {"type": "object"})
USER = Text("user", "Check inventory.")


def message(*texts):
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "status": "completed",
        "content": [
            {"type": "output_text", "text": v, "annotations": []} for v in texts
        ],
    }


def call(call_id, name="stock"):
    return {
        "id": "fc_" + call_id,
        "type": "function_call",
        "call_id": call_id,
        "name": name,
        "status": "completed",
        "arguments": '{"sku":"A"}',
    }


def reasoning(**fields):
    return {
        "id": "rs_test",
        "type": "reasoning",
        "status": "completed",
        "summary": [],
        **fields,
    }


def response(*items, **fields):
    return httpx.Response(
        200,
        json={
            "object": "response",
            "id": "resp_test",
            "status": "completed",
            "output": list(items),
            "error": None,
            **fields,
        },
    )


def client(server, profile=None, *, url="https://example.invalid/v1/"):
    def handle(request):
        assert request.method == "POST"
        assert request.url.path == "/v1/responses"
        assert request.headers["authorization"] == "Bearer synthetic-test-key"
        assert request.headers["content-type"] == "application/json"
        body = json.loads(request.content)
        assert body["model"] == "test"
        assert not ({"messages", "max_tokens", "response_format"} & body.keys())
        return server(body)

    return Responses(
        base_url=url,
        model="test",
        api_key="synthetic-test-key",
        profile=profile,
        transport=httpx.MockTransport(handle),
    )


if TYPE_CHECKING:
    from llk_stack.llm_client.core import ExtensionBlock

    instance = Responses(base_url="", model="", api_key="")
    assert_type(instance.session().export(), Ledger[ResponseBlocks])
    instance.session().append(ExtensionBlock())  # ty: ignore[invalid-argument-type]


@pytest.mark.parametrize(
    "url",
    [
        "https://example.invalid",
        "https://example.invalid/",
        "https://example.invalid/v1",
        "https://example.invalid/v1/",
    ],
)
def test_responses_request_items_and_usage(url):
    def server(body):
        assert body == {
            "model": "test",
            "store": False,
            "temperature": 0,
            "max_output_tokens": 99,
            "input": [
                {
                    "type": "message",
                    "role": "system",
                    "content": [{"type": "input_text", "text": "sys"}],
                },
                {
                    "type": "message",
                    "role": "user",
                    "content": [{"type": "input_text", "text": "Check inventory."}],
                },
                {
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": "ok"}],
                },
                {
                    "type": "message",
                    "role": "developer",
                    "content": [{"type": "input_text", "text": "late"}],
                },
                {
                    "type": "message",
                    "role": "user",
                    "content": [{"type": "input_text", "text": "再见"}],
                },
            ],
        }
        return response(
            message("ab", "cd"),
            usage={
                "input_tokens": 70,
                "input_tokens_details": {"cached_tokens": 60},
                "output_tokens": 10,
                "output_tokens_details": {"reasoning_tokens": 7},
            },
        )

    async def run():
        async with client(
            server, ResponsesProfile(request_options={"temperature": 0}), url=url
        ) as api:
            s = api.session()
            s.append(Instruction("system", "sys"), USER, Text("model", "ok"))
            s.append(Instruction("developer", "late"), Text("user", "再见"))
            result = await s.generate(max_output_tokens=99)
            assert result.text == "abcd"
            assert result.finish_reason == "stop"
            assert result.usage == Usage(70, 10, 60, 7)
            assert isinstance(result, ResponsesResult)
            assert result.response_id == "resp_test"
            assert s.blocks[-1] == Text("model", "abcd")

    asyncio.run(run())


def test_ordered_native_outputs_manual_calls_and_trim():
    items = [
        reasoning(content=[{"type": "reasoning_text", "text": "hidden"}]),
        message("first", " part"),
        call("one"),
        {**message("between"), "id": "msg_two"},
        call("two", "price"),
    ]
    requests = []

    def server(body):
        requests.append(body)
        if len(requests) == 1:
            return response(*items)
        return response(message("done"))

    async def run():
        async with client(server) as api:
            s = api.session()
            s.append(Instruction("system", "brief"), STOCK, PRICE, USER)
            result = await s.generate()
            assert result.blocks == (
                Thinking("hidden"),
                Text("model", "first part"),
                ToolCall("one", "stock", {"sku": "A"}),
                Text("model", "between"),
                ToolCall("two", "price", {"sku": "A"}),
            )
            assert s.pending_calls == result.calls
            assert result.finish_reason == "tool_calls" and "hidden" not in result.text
            assert "hidden" not in repr(result)
            assert [t["name"] for t in requests[0]["tools"]] == ["stock", "price"]
            assert requests[0]["tools"][0] == {
                "type": "function",
                "name": "stock",
                "description": STOCK.description,
                "parameters": STOCK.input_schema,
            }
            branch = s.fork()
            branch.append(ToolResult("two", "8"))
            with pytest.raises(ValueError, match="pending"):
                await branch.generate()
            branch.append(ToolResult("one", "5"))
            assert (await branch.generate()).text == "done"
            assert requests[1]["input"] == [
                *requests[0]["input"],
                *items,
                {"type": "function_call_output", "call_id": "two", "output": "8"},
                {"type": "function_call_output", "call_id": "one", "output": "5"},
            ]
            assert len(s.pending_calls) == 2
            branch.trim(7)
            assert [c.id for c in branch.pending_calls] == ["one"]
            branch.append(ToolResult("one", "3"))
            await branch.generate()
            assert requests[2]["input"][2:-1] == items[:3]
            assert requests[2]["input"][-1]["call_id"] == "one"
            assert len(s.blocks) == 9

    asyncio.run(run())


@pytest.mark.parametrize(
    "item,fields",
    [
        (
            reasoning(summary=[{"type": "summary_text", "text": "test summary"}]),
            ("reasoning.summary",),
        ),
        (
            reasoning(encrypted_content="opaque-string"),
            ("reasoning.encrypted_content",),
        ),
        (
            reasoning(
                content=[{"type": "reasoning_text", "text": "raw"}],
                summary=[{"type": "summary_text", "text": "test summary"}],
            ),
            ("reasoning.content", "reasoning.summary"),
        ),
    ],
)
def test_special_reasoning_remains_opaque_on_replay_and_export(item, fields):
    seen = []

    def server(body):
        seen.append(body)
        return response(item, message("answer"))

    async def run():
        async with client(server) as api:
            s = api.session()
            s.append(USER)
            result = await s.generate()
            assert isinstance(result, ResponsesResult)
            assert result.reasoning_fields == fields
            assert isinstance(result.blocks[0], ReasoningItem)
            assert result.text == "answer"
            assert "test summary" not in repr(result) and "opaque-string" not in repr(
                result
            )
            assert not s.compatible(Qwen38FlashNext().block_set)
            snapshot = s.export().to_bytes()
            with pytest.raises(ValueError):
                Ledger.from_bytes(snapshot)
            restored = Ledger.from_bytes(
                snapshot, extensions=(*TOOL_BLOCKS, ReasoningItem)
            )
            assert restored == s.export()
            s2 = api.session(restored)
            s2.append(USER)
            await s2.generate()
            assert seen[1]["input"][1] == item

    asyncio.run(run())


def test_interchange_with_qwen_and_atomic_append():
    seen = []

    def server(body):
        seen.append(body)
        return response(message("yes"))

    async def run():
        async with client(server) as api:
            history = Ledger(
                (
                    STOCK,
                    USER,
                    Thinking("deliberation"),
                    ToolCall("a", "stock", {}),
                    ToolResult("a", "7"),
                )
            )
            assert history.compatible(api.block_set)
            s = api.session(history)
            snapshot = s.export()
            for invalid in (
                (PRICE, PRICE),
                (ToolCall("a", "stock", {}),),
                (ToolCall("b", "absent", {}),),
                (ToolResult("a", "bad"),),
                (ToolCall("b", "stock", {}), USER),
            ):
                with pytest.raises(ValueError):
                    s.append(*invalid)
                assert s.export() == snapshot
                assert not Ledger((*history.blocks, *invalid)).compatible(api.block_set)
            await s.generate()
            assert [t["name"] for t in seen[0]["tools"]] == ["stock"]
            assert [i["type"] for i in seen[0]["input"]] == [
                "message",
                "reasoning",
                "function_call",
                "function_call_output",
            ]
            assert seen[0]["input"][1] == {
                "type": "reasoning",
                "content": [{"type": "reasoning_text", "text": "deliberation"}],
                "summary": [],
            }
            assert seen[0]["input"][2]["arguments"] == "{}"
            assert s.compatible(Qwen38FlashNext().block_set)

    asyncio.run(run())


def test_automatic_and_manual_bindings_use_call_ids():
    seen = []

    def server(body):
        seen.append(body)
        if len(seen) == 1:
            return response(call("first"), call("second", "price"))
        return response(message("complete"))

    async def run():
        async with client(server) as api:
            s = api.session()
            s.append(STOCK, PRICE, USER)
            first = await s.run(ToolSet({"stock": lambda args: "stock " + args["sku"]}))
            assert first.stop_reason == "manual" and first.steps == 1
            assert first.pending_calls[0].id == "second"
            s.append(ToolResult("second", "42"))
            last = await s.run(ToolSet({}), max_steps=1)
            assert last.stop_reason == "complete" and last.steps == 1
            assert seen[1]["input"][-2:] == [
                {
                    "type": "function_call_output",
                    "call_id": "first",
                    "output": "stock A",
                },
                {"type": "function_call_output", "call_id": "second", "output": "42"},
            ]

    asyncio.run(run())


def test_explicit_response_ids_are_branch_local_and_trim_discards_the_cursor():
    seen = []

    def server(body):
        seen.append(body)
        return response(message("answer"), id="resp_" + str(len(seen)))

    async def run():
        async with client(
            server, ResponsesProfile(use_previous_response_id=True)
        ) as api:
            s = api.session()
            s.append(STOCK, USER)
            await s.generate()
            with pytest.raises(ValueError, match="new input"):
                await s.generate()
            fork = s.fork()
            for session in (s, fork, s):
                session.append(Text("user", "next"))
                await session.generate()
            assert all(
                r["store"] is True
                and len(r["input"]) == 1
                and r["tools"] == seen[0]["tools"]
                for r in seen
            )
            assert [r.get("previous_response_id") for r in seen] == [
                None,
                "resp_1",
                "resp_1",
                "resp_2",
            ]
            s.trim(3)
            s.append(Text("user", "edit"))
            await s.generate()
            assert "previous_response_id" not in seen[-1]
            assert seen[-1]["input"][1] == message("answer")
            assert len(seen[-1]["input"]) == 3
            resumed = api.session(fork.export())
            resumed.append(USER)
            await resumed.generate()
            assert "previous_response_id" not in seen[-1]
            assert len(seen[-1]["input"]) == 5

    asyncio.run(run())


def test_id_mode_requires_an_id_and_never_falls_back_on_rejection():
    seen = []

    def server(body):
        seen.append(body)
        if len(seen) == 1:
            return response(message("unusable"), id=None)
        if len(seen) == 2:
            return response(message("ok"))
        return httpx.Response(400, json={"error": {"message": "rejected"}})

    async def run():
        async with client(
            server, ResponsesProfile(use_previous_response_id=True)
        ) as api:
            s = api.session()
            s.append(USER)
            with pytest.raises(ValueError, match="Missing response ID"):
                await s.generate()
            assert tuple(s.blocks) == (USER,)
            await s.generate()
            s.append(USER)
            with pytest.raises(httpx.HTTPStatusError):
                await s.generate()
            assert len(seen) == 3 and seen[-1]["previous_response_id"] == "resp_test"
            assert len(seen[-1]["input"]) == 1

    asyncio.run(run())


@pytest.mark.parametrize(
    "bad",
    [
        response(),
        response(message("bad"), object="chat.completion"),
        response(message("bad"), id="  "),
        response(message("bad"), status="failed"),
        response(message("bad"), status="in_progress"),
        response(message("bad"), error={"message": "private"}),
        response(call("c"), error={}),
        response(call("c"), {"type": "unknown"}),
        response({"type": "unknown"}),
        response(
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "unsupported"}],
            }
        ),
        response({"type": "message", "role": "user", "content": []}),
        response(
            {"type": "reasoning", "content": [{"type": "reasoning_text", "text": 1}]}
        ),
        response({**call("c"), "arguments": "[]"}),
        response({**call("c"), "arguments": "broken"}),
        response({**call("c"), "call_id": ""}),
        response({**call("c"), "status": "incomplete"}),
        response(
            call("c"),
            status="incomplete",
            incomplete_details={"reason": "max_output_tokens"},
        ),
        response(call("c"), call("c")),
        response(call("c", "undeclared")),
    ],
)
def test_bad_outputs_never_partially_append_or_execute(bad):
    requests = []

    def server(body):
        requests.append(body)
        return bad if len(requests) == 1 else response(message("good"))

    async def run():
        executed = []

        def unexpected(args):
            executed.append(args)
            return "unexpected"

        async with client(server) as api:
            s = api.session()
            s.append(STOCK, USER)
            before = s.export()
            with pytest.raises(ValueError):
                await s.run(ToolSet({"stock": unexpected}))
            assert not executed and s.export() == before
            assert (await s.generate()).text == "good"
            assert requests[0] == requests[1]

    asyncio.run(run())


def test_length_and_legacy_usage_counters():
    def server(body):
        return response(
            {**message("start"), "status": "incomplete"},
            status="incomplete",
            incomplete_details={"reason": "max_output_tokens"},
            usage={
                "prompt_tokens": 40,
                "completion_tokens": 4,
                "prompt_tokens_details": {"cached_tokens": 8},
                "completion_tokens_details": {"reasoning_tokens": 2},
            },
        )

    async def run():
        async with client(server) as api:
            s = api.session()
            s.append(USER)
            result = await s.generate(max_output_tokens=4)
            assert result.finish_reason == "length" and result.text == "start"
            assert result.usage == Usage(40, 4, 8, 2)

    asyncio.run(run())


def test_limit_can_end_inside_reasoning_without_a_text_message():
    def server(body):
        return response(
            reasoning(
                status="incomplete",
                content=[{"type": "reasoning_text", "text": "synthetic"}],
            ),
            status="incomplete",
            incomplete_details={"reason": "max_output_tokens"},
            usage={"output_tokens": 1},
        )

    async def run():
        async with client(server) as api:
            session = api.session()
            session.append(USER)
            result = await session.generate(max_output_tokens=1)
            assert result.finish_reason == "length" and not result.calls
            assert result.text == "" and result.usage.output_tokens == 1
            assert result.blocks == (Thinking("synthetic"),)

    asyncio.run(run())


def test_server_cursor_and_native_items_survive_a_malformed_followup():
    seen = []

    def server(body):
        seen.append(body)
        if len(seen) == 1:
            return response(message("ready"), id="root")
        if len(seen) == 2:
            return response(message("partial"), call("bad", "unknown"), id="invalid")
        return response(message("recovered"), id="child")

    async def run():
        async with client(
            server, ResponsesProfile(use_previous_response_id=True)
        ) as api:
            s = api.session()
            s.append(USER)
            await s.generate()
            s.append(Text("user", "next"))
            before = s.export()
            with pytest.raises(ValueError, match="Undeclared"):
                await s.generate()
            assert s.export() == before and not s.pending_calls
            assert (await s.generate()).text == "recovered"
            assert seen[1] == seen[2] and seen[2]["previous_response_id"] == "root"

    asyncio.run(run())


@pytest.mark.parametrize(
    "key",
    [
        "input",
        "model",
        "tools",
        "store",
        "previous_response_id",
        "conversation",
        "max_output_tokens",
        "stream",
        "background",
    ],
)
def test_client_owns_request_fields(key):
    with pytest.raises(ValueError, match="reserved"):
        ResponsesProfile(request_options={key: True})


def test_refusal_is_visible_but_never_a_successful_tool_answer():
    denied = {
        "type": "message",
        "role": "assistant",
        "content": [{"type": "refusal", "refusal": "cannot answer"}],
    }
    bodies = []

    def server(body):
        bodies.append(body)
        if len(bodies) == 1:
            return response(denied)
        return response(denied, call("c"))

    async def run():
        async with client(server) as api:
            session = api.session()
            session.append(STOCK, USER)
            result = await session.generate()
            assert (
                result.text == "cannot answer"
                and result.finish_reason == "content_filter"
            )
            session.append(USER)
            before = session.export()
            with pytest.raises(ValueError, match="Refusal"):
                await session.generate()
            assert bodies[1]["input"][1] == denied and session.export() == before

    asyncio.run(run())


def test_input_encoding_is_incremental_even_when_forked_or_trimmed():
    observed = []

    class Counting(ResponsesProfile):
        def encode(self, block):
            observed.append(block)
            return super().encode(block)

    async def run():
        async with client(lambda _: response(message("ok")), Counting()) as api:
            session = api.session()
            session.append(USER)
            await session.generate()
            branch = session.fork()
            second = Text("user", "follow-up")
            branch.append(second)
            await branch.generate()
            branch.trim(2)
            await branch.generate()
            assert observed == [USER, second]
            assert len(session.blocks) == 2

    asyncio.run(run())


def test_late_definition_is_in_order_callable_and_scoped_to_its_branch():
    requests = []
    profile = ResponsesProfile(inline_tools=frozenset({"price"}))

    def server(body):
        requests.append(body)
        if len(requests) == 2:
            return response(call("deal", "price"))
        return response(message("ok"))

    async def run():
        async with client(server, profile) as api:
            s = api.session()
            s.append(STOCK, USER)
            await s.generate()
            branch = s.fork()
            branch.append(PRICE, Text("user", "get price"))
            assert branch.compatible(api.block_set)
            assert not branch.compatible(Qwen38FlashNext().block_set)
            result = await branch.run(ToolSet({"price": lambda args: "42"}))
            assert result.steps == 2 and result.stop_reason == "complete"
            assert [i["type"] for i in requests[1]["input"]] == [
                "message",
                "message",
                "additional_tools",
                "message",
            ]
            assert requests[1]["input"][2] == {
                "type": "additional_tools",
                "role": "developer",
                "tools": [profile.tool(PRICE)],
            }
            assert requests[2]["input"][-1] == {
                "type": "function_call_output",
                "call_id": "deal",
                "output": "42",
            }
            assert all(b["tools"] == [profile.tool(STOCK)] for b in requests)
            assert branch.blocks[3] == PRICE and PRICE not in s.blocks
            with pytest.raises(ValueError, match="Undeclared"):
                s.append(ToolCall("other", "price", {}))
            with pytest.raises(ValueError, match="Duplicate"):
                branch.append(PRICE)
            branch.trim(4)
            branch.append(Text("user", "again"))
            await branch.generate()
            assert requests[-1]["input"][:-1] == requests[1]["input"][:-1]
            branch.trim(3)
            with pytest.raises(ValueError, match="Undeclared"):
                branch.append(ToolCall("retry", "price", {}))
            branch.append(PRICE)

    asyncio.run(run())


@pytest.mark.parametrize("enabled", [False, True])
def test_empty_summary_policy_applies_to_native_and_rehydrated_items(enabled):
    original = reasoning(content=[{"type": "reasoning_text", "text": "synthetic"}])
    seen = []

    def server(body):
        seen.append(body)
        return response(original, message("ready"))

    async def run():
        profile = ResponsesProfile(omit_empty_reasoning_summary=enabled)
        async with client(server, profile) as api:
            s = api.session()
            s.append(USER)
            await s.generate()
            restored = api.session(Ledger.from_bytes(s.export().to_bytes()))
            for sess in (s, restored):
                sess.append(USER)
                await sess.generate()
            for body in seen[1:]:
                item = body["input"][1]
                assert ("summary" not in item) == enabled
                assert item["content"] == original["content"]
            assert seen[1]["input"][1]["id"] == "rs_test"
            assert original["summary"] == []
            assert s.blocks[1] == restored.blocks[1] == Thinking("synthetic")
            for extra in (
                {"summary": [{"type": "summary_text", "text": "s"}]},
                {"encrypted_content": "opaque"},
            ):
                item = {**original, **extra}
                assert profile.prepare_item(item) == item

    asyncio.run(run())
