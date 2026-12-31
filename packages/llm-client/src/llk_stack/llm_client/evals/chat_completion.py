"""Capability probes for Chat Completions through the llm-client backend."""

from collections.abc import Sequence

from .cache import CACHE
from .client_tools import CLIENT_TOOLS
from .context import BASELINE, CONTEXT
from .reasoning import REASONING
from .runner import Probe, select_probes
from .tools import TOOLS

PROBES = (BASELINE, *CONTEXT, *CACHE, *REASONING, *TOOLS, *CLIENT_TOOLS)


def select(names: Sequence[str] = ()) -> tuple[Probe, ...]:
    return select_probes(PROBES, names)
