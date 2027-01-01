"""Run with LLM_CONNECTION=direct uv run examples/local_messages.py or add --bifrost."""

import argparse
import asyncio
import os

from _connection import connection, messages_base_url
from _inventory import STOCK, lookup_stock

from llk_stack.llm_client.backends.messages import Messages
from llk_stack.llm_client.core import Text
from llk_stack.llm_client.profiles.messages import MessagesProfile
from llk_stack.llm_client.tools import ToolDefinition, ToolReferenceResult, ToolSet

SEARCH = ToolDefinition(
    "search_tools",
    "Discover the inventory lookup function.",
    {"type": "object", "properties": {}, "additionalProperties": False},
)


async def main(*, bifrost: bool) -> None:
    settings = connection(os.getenv("LLM_CONNECTION", "default"))
    async with Messages(
        base_url=messages_base_url(settings["BASE_URL"], bifrost=bifrost),
        model=settings["MODEL_ID"],
        api_key=settings["API_KEY"],
        profile=MessagesProfile(deferred_tools=frozenset({STOCK.name})),
    ) as client:
        session = client.session()
        session.append(
            SEARCH,
            STOCK,
            Text(
                "user",
                "Search once for the inventory lookup, then call it once for SKU A-100. "
                "Return just the number of units in stock.",
            ),
        )
        first = await session.generate()
        if (
            len(first.calls) != 1
            or first.calls[0].name != SEARCH.name
            or first.calls[0].arguments
        ):
            raise ValueError("Expected one inventory search")
        print("Search", first.usage)

        # Answer discovery manually. The tool definition stays in the ledger.
        session.append(ToolReferenceResult(first.calls[0].id, (STOCK.name,)))
        # Only the local inventory lookup is bound for automatic execution.
        run = await session.run(ToolSet({STOCK.name: lookup_stock}), max_steps=2)
        if run.stop_reason != "complete" or run.steps != 2:
            raise ValueError("Expected an inventory lookup followed by a final answer")
        lookup, answer = run.generations
        print("Lookup", lookup.usage)
        print("Answer", answer.text, answer.usage)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bifrost", action="store_true", help="Use Bifrost's /anthropic integration."
    )
    asyncio.run(main(bifrost=parser.parse_args().bifrost))
