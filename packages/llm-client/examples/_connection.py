"""Select one complete connection for the examples."""

import json
import os
import re
from pathlib import Path

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.profiles.qwen import Qwen38FlashNext

PACKAGE = Path(__file__).resolve().parents[1]


def connection(name: str, directory: Path = PACKAGE) -> dict[str, str]:
    if name == "example" or not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError("Expected an connection name such as default or direct")
    path = directory / "connections" / f"{name}.json"
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing connections/{path.name}. Copy connections/example.json and fill in the values."
        )
    try:
        values = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        raise ValueError(f"Invalid JSON in {path.name}") from None
    settings: dict[str, str] = {}
    for key in ("BASE_URL", "MODEL_ID", "API_KEY"):
        value = values.get(key) if isinstance(values, dict) else None
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Expected a nonblank string for {key} in {path.name}")
        settings[key] = value
    return settings


def example_client():
    settings = connection(os.getenv("LLM_CONNECTION", "default"))
    return ChatCompletion(
        base_url=settings["BASE_URL"],
        model=settings["MODEL_ID"],
        api_key=settings["API_KEY"],
        profile=Qwen38FlashNext(),
    )


def messages_base_url(base_url: str, *, bifrost: bool) -> str:
    """Select Bifrost's Anthropic integration explicitly, without retrying on other paths."""
    if not bifrost:
        return base_url
    base = base_url.rstrip("/").removesuffix("/v1")
    return base if base.endswith("/anthropic") else base + "/anthropic"
