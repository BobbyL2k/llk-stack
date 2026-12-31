"""Run with uv run examples/tool_calling.py from the llm-client package."""

import asyncio

from _connection import example_client
from _inventory import STOCK, lookup_stock

from llk_stack.llm_client.core import Instruction, Text
from llk_stack.llm_client.tools import ToolResult


async def main() -> None:
    async with example_client() as client:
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
                session.append(ToolResult(call.id, lookup_stock(args)))
        raise RuntimeError("Tool loop exceeded four generations")


if __name__ == "__main__":
    asyncio.run(main())
