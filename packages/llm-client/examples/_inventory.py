"""Synthetic inventory for the tool examples."""

import json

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
