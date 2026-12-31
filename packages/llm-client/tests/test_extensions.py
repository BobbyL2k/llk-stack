import asyncio
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, Never, assert_type

import httpx
import pytest

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.core import (
    Block,
    ExtensionBlock,
    Instruction,
    Ledger,
    Text,
    Thinking,
)
from llk_stack.llm_client.profiles.base import ChatProfile
from llk_stack.llm_client.profiles.qwen import Qwen38FlashNext
from llk_stack.llm_client.tools import ToolBlocks


@dataclass(frozen=True, slots=True)
class ExampleHint(ExtensionBlock):
    kind: ClassVar[str] = "example.hint"
    text: str


class ExampleProfile(ChatProfile[ExampleHint]):
    @property
    def block_types(self) -> tuple[type[Block | ExampleHint], ...]:
        return (*super().block_types, ExampleHint)

    def encode(self, block: Block | ExampleHint) -> dict:
        if isinstance(block, ExampleHint):
            return {"role": "hint", "content": block.text}
        return super().encode(block)


if TYPE_CHECKING:
    # Expected errors must stay specific. ty flags unused ignores if these
    # invalid calls ever start passing type checks.
    example = ChatCompletion(
        base_url="", model="", api_key="", profile=ExampleProfile()
    )
    plain = ChatCompletion(base_url="", model="", api_key="")
    qwen = ChatCompletion(base_url="", model="", api_key="", profile=Qwen38FlashNext())
    assert_type(example, ChatCompletion[ExampleHint])
    assert_type(plain, ChatCompletion[Never])
    assert_type(qwen, ChatCompletion[ToolBlocks])
    hint = ExampleHint("test")
    fork = example.session(plain.session().export()).fork()
    fork.append(Text("user", "one"), hint)
    assert_type(fork.export(), Ledger[ExampleHint])
    assert_type(fork.blocks[0], Block | ExampleHint)
    plain.session().append(hint)  # ty: ignore[invalid-argument-type]
    qwen.session().fork().append(hint)  # ty: ignore[invalid-argument-type]
    qwen.session(fork.export())  # ty: ignore[invalid-argument-type]
    qwen.session(fork.export().for_target(qwen.block_set))


def test_extension_replay_and_compatibility():
    calls = []

    def handler(request):
        calls.append(json.loads(request.content)["messages"])
        message = {"role": "assistant", "content": "ok"}
        return httpx.Response(
            200, json={"choices": [{"message": message, "finish_reason": "stop"}]}
        )

    async def run():
        async with ChatCompletion(
            base_url="http://test",
            model="example",
            api_key="test",
            profile=ExampleProfile(),
            transport=httpx.MockTransport(handler),
        ) as client:
            session = client.session()
            session.append(Text("user", "one"))
            target_blocks = Qwen38FlashNext().block_set
            assert session.compatible(target_blocks)
            original = session.export().for_target(target_blocks)
            assert_type(original, Ledger[ToolBlocks])
            fork = session.fork()
            fork.append(ExampleHint("test"))
            snapshot = fork.export()
            assert fork.compatible(client.block_set)
            assert snapshot.compatible(client.block_set)
            assert not fork.compatible(target_blocks)
            assert not snapshot.compatible(target_blocks)
            with pytest.raises(TypeError, match="example.hint"):
                snapshot.for_target(target_blocks)
            data = snapshot.to_bytes()
            with pytest.raises(ValueError, match="Invalid ledger block"):
                Ledger.from_bytes(data)
            restored = Ledger.from_bytes(data, extensions=(ExampleHint,))
            assert_type(restored, Ledger[ExampleHint])
            assert restored == snapshot
            await client.session(restored).generate()
            assert calls == [
                [
                    {"role": "user", "content": "one"},
                    {"role": "hint", "content": "test"},
                ]
            ]
            fork.trim(1)
            assert fork.compatible(target_blocks)
            assert fork.export().for_target(target_blocks) == original

        async with ChatCompletion(
            base_url="http://test",
            model="qwen",
            api_key="test",
            profile=Qwen38FlashNext(),
            transport=httpx.MockTransport(handler),
        ) as qwen:
            target = qwen.session(original)
            with pytest.raises(TypeError, match="Unsupported block"):
                target.append(ExampleHint("test"))  # ty: ignore[invalid-argument-type]
            assert target.export() == original

    asyncio.run(run())


def test_target_checks_types_and_history_independently_of_generation():
    strict = Qwen38FlashNext().block_set
    permissive = Qwen38FlashNext(instruction_policy="api").block_set
    generic = ChatProfile().block_set
    user = Text("user", "one")
    late = Ledger((user, Instruction("system", "later")))
    assert late.compatible(generic)
    assert late.compatible(permissive)
    assert not late.compatible(strict)
    with pytest.raises(ValueError, match="system"):
        late.for_target(strict)
    assert late.for_target(permissive) is late

    pending = Ledger((user, Thinking("pending")))
    assert pending.compatible(strict)
    assert not pending.compatible(generic)
    assert not Ledger((*pending.blocks, user)).compatible(permissive)
    assert Ledger().compatible(strict)
