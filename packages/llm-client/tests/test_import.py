import subprocess
import sys
from pathlib import Path


def test_core_import_without_provider_dependencies() -> None:
    # A clean interpreter without site-packages cannot load HTTPX or provider SDKs.
    subprocess.run(
        [
            sys.executable,
            "-ES",
            "-c",
            """
import sys
import llk_stack.llm_client
import llk_stack.llm_client.backends
import llk_stack.llm_client.profiles
import llk_stack.llm_client.core
assert "llk_stack.llm_client.backends.chat_completion" not in sys.modules
assert "llk_stack.llm_client.backends.responses" not in sys.modules
assert "llk_stack.llm_client.backends.messages" not in sys.modules
assert "llk_stack.llm_client.profiles.messages" not in sys.modules
assert "llk_stack.llm_client.profiles.responses" not in sys.modules
assert "llk_stack.llm_client.profiles.qwen" not in sys.modules
""",
        ],
        cwd=Path(__file__).resolve().parents[1] / "src",
        check=True,
    )
