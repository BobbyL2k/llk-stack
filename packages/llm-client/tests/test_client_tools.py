"""Strict profiles must keep the same ledger across discovery transports."""

import asyncio
import json

import httpx
import pytest

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.backends.responses import Responses
from llk_stack.llm_client.core import Ledger, Text
from llk_stack.llm_client.profiles.chat_completion import ChatCompletionProfile
from llk_stack.llm_client.profiles.messages import MessagesProfile
from llk_stack.llm_client.profiles.qwen import Qwen38FlashNext
from llk_stack.llm_client.profiles.responses import ResponsesProfile
from llk_stack.llm_client.tools import (
    TOOL_BLOCKS,
    ToolCall,
    ToolDefinition,
    ToolReferenceResult,
    ToolResult,
    ToolSet,
)

from .test_evals import reply
from .test_response_evals import answer

FIND = ToolDefinition("find", "Discover tools", {"type": "object"})
USER = Text("user", "Find stock")
CALL = ToolCall("search", "find", {})
STOCK = ToolDefinition("stock", "Hidden café", {"type": "object"}, {"type": "integer"})
PRICE = ToolDefinition("price", "Hidden price", {"type": "object"})
HIDDEN = frozenset({"stock", "price"})
REF = ToolReferenceResult(CALL.id, ("stock",))
LOOKUP = ToolCall("next", "stock", {})


@pytest.fixture(params=[ChatCompletionProfile, Qwen38FlashNext, ResponsesProfile])
def profile(request):
    return request.param(tool_loading_policy="client", deferred_tools=HIDDEN)


def client(profile, handler):
    cls = Responses if isinstance(profile, ResponsesProfile) else ChatCompletion
    return cls(
        base_url="https://test.invalid",
        model="test",
        api_key="test",
        profile=profile,
        transport=httpx.MockTransport(handler),
    )


@pytest.mark.parametrize("late", [True, False])
def test_discovery_roundtrip(profile, late):
    sent = []

    def wire(request):
        body = json.loads(request.content)
        sent.append(body)
        responses = "input" in body
        assert [t.get("function", t)["name"] for t in body["tools"]] == ["find"]
        assert "defer_loading" not in str(body)
        assert "Hidden price" not in str(body)
        if len(sent) == 1:
            assert "Hidden café" not in str(body)
            name = "find"
        elif len(sent) % 2 == 0:
            item = body["input" if responses else "messages"][-1]
            if responses:
                assert (
                    item["type"] == "function_call_output"
                    and item["call_id"] == "search"
                )
                output = item["output"]
            else:
                assert item["role"] == "tool" and item["tool_call_id"] == "search"
                output = item["content"]
            assert json.loads(output) == [
                {
                    "name": "stock",
                    "description": STOCK.description,
                    "parameters": STOCK.input_schema,
                }
            ]
            name = "stock"
        else:
            return answer("42") if responses else reply("42")
        call_id = "search" if name == "find" else "next"
        fn = {"name": name, "arguments": "{}"}
        if responses:
            return httpx.Response(
                200,
                json={
                    "object": "response",
                    "id": "rsp",
                    "status": "completed",
                    "output": [{"type": "function_call", "call_id": call_id, **fn}],
                },
            )
        return reply(
            finish="tool_calls",
            tool_calls=[{"type": "function", "id": call_id, "function": fn}],
        )

    async def run():
        async with client(profile, wire) as api:
            s = api.session()
            s.append(FIND)
            if not late:
                s.append(STOCK, PRICE)
            s.append(USER)
            assert (await s.generate()).calls == (CALL,)
            branch = s.fork()
            if late:
                branch.append(STOCK, PRICE, REF)
            else:
                branch.append(REF)
            assert s.pending_calls == (CALL,) and not branch.pending_calls
            snapshot = branch.export()
            assert snapshot.blocks[-1] == REF
            restored = Ledger.from_bytes(snapshot.to_bytes(), extensions=TOOL_BLOCKS)
            assert snapshot == restored
            assert not restored.compatible(ResponsesProfile().block_set)
            assert not restored.compatible(Qwen38FlashNext().block_set)
            if not late:
                assert restored.compatible(
                    MessagesProfile(deferred_tools=HIDDEN).block_set
                )
            for current in (branch, api.session(restored.for_target(api.block_set))):
                r = await current.run(
                    ToolSet({"stock": lambda args: "42"}), max_steps=2
                )
                assert r.steps == 2 and r.generations[-1].text == "42"
            assert sent[1:3] == sent[3:5]
            branch.trim(len(snapshot.blocks) - 1)
            assert branch.pending_calls == (CALL,)
            for other in (branch, s):
                with pytest.raises(ValueError, match="not been loaded"):
                    other.append(ToolResult("search", "stock"), LOOKUP)
                assert other.pending_calls == (CALL,)

    asyncio.run(run())


def test_invalid_reference_is_atomic(profile):
    async def run():
        async with client(profile, lambda request: pytest.fail()) as api:
            s = api.session()
            s.append(FIND, STOCK, USER, CALL)
            before = s.export()
            for batch in (
                (REF, ToolCall("c", "price", {})),
                (ToolReferenceResult("unknown", ("stock",)),),
                (ToolReferenceResult(CALL.id, ("find",)),),
                (ToolReferenceResult(CALL.id, ("price",)), PRICE),
                (PRICE, ToolReferenceResult(CALL.id, ("price", "missing"))),
                (STOCK,),
            ):
                assert not Ledger((*before.blocks, *batch)).compatible(api.block_set)
                with pytest.raises(ValueError):
                    s.append(*batch)
                assert s.export() == before
            s.append(PRICE, ToolReferenceResult(CALL.id, ("price", "stock")), LOOKUP)
            assert s.pending_calls == (LOOKUP,)

    asyncio.run(run())


@pytest.mark.parametrize("responses", [False, True])
@pytest.mark.parametrize(
    ("probe", "fault", "verdict"),
    [
        ("client_visibility", "drop", "not_observed"),
        ("client_call", "drop", "not_observed"),
        ("client_result", "drop", "not_observed"),
        ("client_types", "coerce", "not_observed"),
        ("client_cache", "drop", "inconclusive"),
        ("client_cache", "cold", "not_observed"),
        ("client_visibility_cache", "cold", "not_observed"),
        ("client_visibility_cache", "drop", "inconclusive"),
    ],
)
def test_missing_evidence(responses, probe, fault, verdict):
    from .discovery import discovery
    from .test_evals import reference
    from .test_evals import run as chat
    from .test_response_evals import run as responses_run

    cache = set()

    def alter(body):
        item = body["input" if responses else "messages"][-1]
        field = "output" if responses else "content"
        if not str(item.get(field)).startswith("["):
            return None
        if fault == "drop":
            item[field] = "[]"
        result = discovery(body, None if fault == "cold" else cache)
        assert result
        if fault != "coerce":
            return result
        data = result.json()
        call = (
            data["output"][0]
            if responses
            else data["choices"][0]["message"]["tool_calls"][0]["function"]
        )
        args = json.loads(call["arguments"])
        args["active"] = 1
        call["arguments"] = json.dumps(args)
        return httpx.Response(200, json=data)

    if responses:
        findings, _ = responses_run(probe, reply=alter)
    else:
        findings = chat(lambda body: alter(body) or reference(body, cache=cache), probe)
    assert findings[-1].status == verdict
