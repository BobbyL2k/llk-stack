"""Run with uv run examples/tool_calling_auto.py from the llm-client package."""

import asyncio

from _connection import example_client
from _inventory import STOCK, lookup_stock

from llk_stack.llm_client.core import Instruction, Text
from llk_stack.llm_client.tools import ToolSet


async def main() -> None:
    async with example_client() as client:
        session = client.session()
        session.append(
            Instruction("system", "Use the stock tool for inventory. Answer briefly."),
            STOCK,
            Text("user", "How many units of SKU A-100 are in stock?"),
        )
        bindings = ToolSet({STOCK.name: lookup_stock})
        run = await session.run(bindings, max_steps=4, max_output_tokens=1024)
        print(f"Used {run.steps} model steps")
        if run.stop_reason != "complete":
            raise RuntimeError(f"Inventory loop stopped early ({run.stop_reason})")
        print(run.generations[-1].text)


if __name__ == "__main__":
    asyncio.run(main())
