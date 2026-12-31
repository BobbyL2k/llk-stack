"""Run with uv run examples/local.py from the llm-client package."""

import asyncio

from _connection import example_client

from llk_stack.llm_client.core import Instruction, Ledger, Text


async def main() -> None:
    async with example_client() as client:
        session = client.session()
        session.append(
            Instruction("system", "Respond with just the answer."),
            Text("user", "Remember the word 'orchid'. Reply with OK."),
        )
        first = await session.generate(max_output_tokens=512)
        print(first.text, first.finish_reason, first.usage)

        saved = session.export().to_bytes()
        resumed = client.session(Ledger.from_bytes(saved))
        resumed.append(Text("user", "What word did I ask you to remember?"))
        second = await resumed.generate(max_output_tokens=512)
        print(second.text, second.finish_reason, second.usage)


if __name__ == "__main__":
    asyncio.run(main())
