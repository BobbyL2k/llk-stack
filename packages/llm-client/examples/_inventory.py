"""Shared local Qwen setup and synthetic inventory for the tool examples."""

import json
import os
from pathlib import Path

from dotenv import load_dotenv

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.profiles.qwen import Qwen38FlashNext
from llk_stack.llm_client.tools import ToolDefinition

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


def lookup_stock(args: dict) -> str:
    count = stock(args["sku"])
    print(f"stock({args['sku']!r}) returned {count}")
    return json.dumps({"count": count})


def inventory_client():
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    return ChatCompletion(
        base_url=os.environ["BASE_URL"],
        model=os.environ["MODEL_ID"],
        api_key=os.environ["API_KEY"],
        profile=Qwen38FlashNext(),
    )
