"""Run with uv run examples/local.py from the llm-client package."""

import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.core import Instruction, Ledger, Text
from llk_stack.llm_client.profiles.qwen import Qwen38FlashNext


async def main() -> None:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    async with ChatCompletion(
        base_url=os.environ["BASE_URL"],
        model=os.environ["MODEL_ID"],
        profile=Qwen38FlashNext(),
        api_key=os.environ["API_KEY"],
    ) as client:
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
