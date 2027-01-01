"""Run with uv run examples/local_responses.py from the llm-client package."""

import asyncio
import os

from _connection import connection

from llk_stack.llm_client.backends.responses import Responses
from llk_stack.llm_client.core import Instruction, Text


async def main() -> None:
    settings = connection(os.getenv("LLM_CONNECTION", "default"))
    async with Responses(
        base_url=settings["BASE_URL"],
        model=settings["MODEL_ID"],
        api_key=settings["API_KEY"],
    ) as client:
        session = client.session()
        session.append(
            Instruction("system", "Respond with just the answer."),
            Text("user", "Remember the label CEDAR740. Reply only READY."),
        )
        first = await session.generate(max_output_tokens=2048)
        print(first.text, first.finish_reason, first.usage)

        # The session replays the original input and all returned items on Basalt.
        session.append(Text("user", "What was the label? Reply with just its value."))
        second = await session.generate(max_output_tokens=2048)
        print(second.text, second.finish_reason, second.usage)


if __name__ == "__main__":
    asyncio.run(main())
