import asyncio
import json
from typing import Any

import httpx
import pytest

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.core import Ledger, Text, Thinking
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
