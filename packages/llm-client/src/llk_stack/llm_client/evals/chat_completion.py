"""Capability probes for Chat Completions through the llm-client backend."""

from collections.abc import Sequence

from .cache import CACHE
from .context import BASELINE, CONTEXT
from .reasoning import REASONING
from .runner import Probe
from .tools import TOOLS

PROBES = (BASELINE, *CONTEXT, *CACHE, *REASONING, *TOOLS)


def select(names: Sequence[str] = ()) -> tuple[Probe, ...]:
    unknown = set(names).difference(p.name for p in PROBES)
    if unknown:
        raise ValueError(f"Unknown probes: {sorted(unknown)}")
    return tuple(p for p in PROBES if not names or p is BASELINE or p.name in names)
