"""Select one complete connection for the examples."""

import os
import re
from pathlib import Path

from dotenv import dotenv_values

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.profiles.qwen import Qwen38FlashNext

PACKAGE = Path(__file__).resolve().parents[1]


def connection(name: str, directory: Path = PACKAGE) -> dict[str, str]:
    if name == "example" or not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError("Expected an environment name such as default or direct")
    path = directory / (".env" if name == "default" else f".env.{name}")
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing {path.name}. Copy .env.example and fill in the values."
        )
    values = dotenv_values(path, interpolate=False)
    settings: dict[str, str] = {}
    for key in ("BASE_URL", "MODEL_ID", "API_KEY"):
        value = values.get(key)
        if not value or not value.strip():
            raise ValueError(f"Missing {key} in {path.name}")
        settings[key] = value
    return settings


def example_client():
    settings = connection(os.getenv("LLM_ENV", "default"))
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
