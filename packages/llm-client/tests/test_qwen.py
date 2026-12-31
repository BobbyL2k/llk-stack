import asyncio
import json
from typing import Any
from unittest.mock import patch

import httpx
import pytest

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.core import Instruction, Ledger, Text, Thinking
from llk_stack.llm_client.profiles.qwen import Qwen38FlashNext


@pytest.mark.parametrize("key", ["reasoning", "reasoning_content"])
def test_qwen_replay(key: str):
    calls = []

    def handler(request):
        calls.append(json.loads(request.content))
        message = {"role": "assistant", key: "prior reasoning", "content": "answer"}
        return httpx.Response(
            200, json={"choices": [{"message": message, "finish_reason": "stop"}]}
        )

    async def run():
        async with ChatCompletion(
            base_url="http://test",
            model="local-alias",
            api_key="test",
            profile=Qwen38FlashNext(reasoning_effort="low"),
            transport=httpx.MockTransport(handler),
        ) as client:
            session = client.session()
            session.append(Text("user", "one"))
            result = await session.generate()
            assert result.text == "answer"
            assert result.blocks == (
                Thinking("prior reasoning"),
                Text("model", "answer"),
            )
            assert "prior reasoning" not in repr(result)
            snapshot = session.export()
            restored = client.session(Ledger.from_bytes(snapshot.to_bytes()))
            branch = session.fork()
            branch.trim(2)
            assert branch.blocks[-1] == Thinking("prior reasoning")
            before = branch.export()
            with pytest.raises(ValueError, match="Incomplete Qwen turn"):
                await branch.generate()
            assert len(calls) == 1
            assert branch.export() == before
            branch.append(Text("model", "answer"))
            for current in (session, restored, branch):
                current.append(Text("user", "two"))
                await current.generate()
            assert calls[1] == calls[2] == calls[3]
            assert calls[1]["messages"] == [
                {"role": "user", "content": "one"},
                {
                    "role": "assistant",
                    "content": "answer",
                    "reasoning_content": "prior reasoning",
                },
                {"role": "user", "content": "two"},
            ]
            assert calls[0]["chat_template_kwargs"] == {
                "enable_thinking": True,
                "preserve_thinking": True,
            }
            assert calls[0]["reasoning_effort"] == "low"

    asyncio.run(run())


def test_qwen_options():
    profile = Qwen38FlashNext(enable_thinking=False, preserve_thinking=False)
    assert profile.options() == {
        "chat_template_kwargs": {"enable_thinking": False, "preserve_thinking": False}
    }
    with pytest.raises(ValueError):
        Qwen38FlashNext(enable_thinking=False, reasoning_effort="low")
    invalid: Any = "high"
    with pytest.raises(ValueError):
        Qwen38FlashNext(reasoning_effort=invalid)


def test_strict_instruction_policy_is_atomic():
    calls = []

    def handler(request):
        calls.append(json.loads(request.content)["messages"])
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"role": "assistant", "content": "ok"},
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    async def run():
        async with ChatCompletion(
            base_url="http://test",
            model="alias",
            api_key="test",
            profile=Qwen38FlashNext(),
            transport=httpx.MockTransport(handler),
        ) as client:
            system = Instruction("system", "first")
            developer = Instruction("developer", "rule")
            with pytest.raises(ValueError, match="developer"):
                client.session(Ledger((developer,)))
            session = client.session()
            with patch.object(Qwen38FlashNext, "messages") as convert:
                with pytest.raises(ValueError, match="system"):
                    session.append(system, system)
                convert.assert_not_called()
            assert not session.blocks
            session.append(system)
            for invalid in (system, developer):
                with pytest.raises(ValueError, match=invalid.source):
                    session.append(Text("user", "discard"), invalid)
                assert session.export() == Ledger((system,))
            assert calls == []
            session.append(Text("user", "hello"))
            await session.generate()
            assert calls == [
                [
                    {"role": "system", "content": "first"},
                    {"role": "user", "content": "hello"},
                ]
            ]
            branch = session.fork()
            with pytest.raises(ValueError, match="system"):
                branch.append(system)
            branch.trim(0)
            branch.append(system)

    asyncio.run(run())


@pytest.mark.parametrize("policy", ["client", "api"])
def test_instruction_conversion_only_affects_request(policy):
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"role": "assistant", "content": "ok"},
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    async def run():
        async with ChatCompletion(
            base_url="http://test",
            model="alias",
            api_key="test",
            profile=Qwen38FlashNext(instruction_policy=policy),
            transport=httpx.MockTransport(handler),
        ) as client:
            history = Ledger(
                (
                    Instruction("system", "initial"),
                    Text("user", "one"),
                    Text("model", "reply"),
                    Instruction("system", "later"),
                    Instruction("developer", "rule"),
                    Text("user", "two"),
                )
            )
            session = client.session()
            for block in history.blocks:
                session.append(block)
            assert session.export() == history
            await session.generate()
            assert session.blocks[3] is history.blocks[3]
            assert session.blocks[4] is history.blocks[4]
            await client.session(history).generate()
            assert requests[0] == requests[1]
            assert "instruction_policy" not in requests[0]
            messages = requests[0]["messages"]
            assert [m["content"] for m in messages] == [b.text for b in history.blocks]
            expected = (
                ["user", "user"] if policy == "client" else ["system", "developer"]
            )
            assert [m["role"] for m in messages] == [
                "system",
                "user",
                "assistant",
                *expected,
                "user",
            ]

            restored = Ledger.from_bytes(session.export().to_bytes())
            assert restored.blocks[:-1] == history.blocks
            async with ChatCompletion(
                base_url="http://test",
                model="alias",
                api_key="test",
                profile=Qwen38FlashNext(instruction_policy="api"),
                transport=httpx.MockTransport(handler),
            ) as other:
                resumed = other.session(restored)
                resumed.append(Text("user", "three"))
                await resumed.generate()
                assert [m["role"] for m in requests[-1]["messages"][3:5]] == [
                    "system",
                    "developer",
                ]

    asyncio.run(run())


@pytest.mark.parametrize("policy", ["strict", "client", "api"])
@pytest.mark.parametrize(
    "invalid",
    [
        Text("user", "next"),
        Thinking("more"),
        Instruction("system", "later"),
        Instruction("developer", "later"),
    ],
)
def test_pending_thinking_requires_model_text(policy, invalid):
    async def run():
        async with ChatCompletion(
            base_url="http://test",
            model="alias",
            api_key="test",
            profile=Qwen38FlashNext(instruction_policy=policy),
        ) as client:
            session = client.session()
            question = Text("user", "one")
            thinking = Thinking("pending")
            with pytest.raises(ValueError, match="followed by model text"):
                session.append(question, thinking, invalid)
            assert not session.blocks

            session.append(question, thinking)
            with pytest.raises(ValueError, match="followed by model text"):
                session.append(invalid)
            assert session.export() == Ledger((question, thinking))
            with pytest.raises(ValueError, match="Incomplete Qwen turn"):
                await session.generate()

            answer = Text("model", "ok")
            follow_up = Text("user", "two")
            session.append(answer, follow_up)
            assert session.export() == Ledger((question, thinking, answer, follow_up))

    asyncio.run(run())
