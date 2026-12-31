"""Run with uv run examples/tool_calling.py from the llm-client package."""

import asyncio
import json
import os
from pathlib import Path

from dotenv import load_dotenv

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.core import Instruction, Text
from llk_stack.llm_client.profiles.qwen import Qwen38FlashNext
from llk_stack.llm_client.tools import ToolDefinition, ToolResult

STOCK = ToolDefinition(
    name="stock",
    description="Look up the current inventory count for a product SKU.",
    input_schema={
        "type": "object",
        "properties": {"sku": {"type": "string"}},
        "required": ["sku"],
        "additionalProperties": False,
    },
)


def stock(sku: str) -> int:
    return {"A-100": 12, "B-200": 4}.get(sku, 0)


async def main() -> None:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    async with ChatCompletion(
        base_url=os.environ["BASE_URL"],
        model=os.environ["MODEL_ID"],
        api_key=os.environ["API_KEY"],
        profile=Qwen38FlashNext(),
    ) as client:
        session = client.session()
        session.append(
            Instruction("system", "Use the stock tool for inventory. Answer briefly."),
            STOCK,
            Text("user", "How many units of SKU A-100 are in stock?"),
        )
        for _ in range(4):
            result = await session.generate(max_output_tokens=1024)
            if not result.calls:
                print(result.text)
                return
            for call in result.calls:
                # Only run the expected local function with validated arguments.
                args = call.arguments
                if (
                    call.name != STOCK.name
                    or set(args) != {"sku"}
                    or not isinstance(args["sku"], str)
                ):
                    raise ValueError("Unexpected stock request")
                count = stock(args["sku"])
                print(f"stock({args['sku']!r}) returned {count}")
                session.append(ToolResult(call.id, json.dumps({"count": count})))
        raise RuntimeError("Tool loop exceeded four generations")


if __name__ == "__main__":
    asyncio.run(main())
