"""Run with uv run examples/tool_calling_hybrid.py from the llm-client package."""

import argparse
import asyncio
import json

from _connection import example_client
from _inventory import STOCK, lookup_stock

from llk_stack.llm_client.core import Instruction, Text
from llk_stack.llm_client.tools import ToolDefinition, ToolResult, ToolSet

PRICE = ToolDefinition(
    name="price",
    description="Look up the unit price in USD for a product SKU.",
    input_schema=STOCK.input_schema,
)


async def main(max_steps: int) -> None:
    async with example_client() as client:
        session = client.session()
        session.append(
            Instruction(
                "system",
                "Call stock and price together in your first response. "
                "Use both results to answer briefly.",
            ),
            STOCK,
            PRICE,
            Text("user", "Can I buy two units of A-100? What is the total cost?"),
        )
        # Both tools are visible to Qwen. Only stock runs automatically.
        bindings = ToolSet({STOCK.name: lookup_stock})
        remaining = max_steps
        while remaining > 0:
            run = await session.run(
                bindings, max_steps=remaining, max_output_tokens=1024
            )
            # Charge every generation, including the one that requested manual work.
            remaining -= run.steps
            print(f"{run.stop_reason} | steps used {run.steps} | remaining {remaining}")
            if run.stop_reason == "complete":
                print(run.generations[-1].text)
                return
            if run.stop_reason == "limit":
                break

            # Stock results are already recorded. Supply only outstanding prices.
            for call in run.pending_calls:
                if call.name != PRICE.name or call.arguments != {"sku": "A-100"}:
                    raise ValueError("Unexpected price request")
                print(f"Manually answering {call.name}({call.arguments}) with $5")
                session.append(ToolResult(call.id, json.dumps({"unit_price_usd": 5})))

        print("Model step budget exhausted before a final answer.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--max-steps", type=int, default=4, help="Total model calls across all runs"
    )
    args = parser.parse_args()
    if args.max_steps < 1:
        parser.error("--max-steps must be positive")
    asyncio.run(main(args.max_steps))
