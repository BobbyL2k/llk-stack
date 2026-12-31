"""Controlled cache and token measurements for Responses prompt placement."""

import json

from ..core import Instruction, Text
from ..profiles.probe import SearchOutput
from ..tools import ToolCall, ToolDefinition, ToolResult
from .cache import _counters, _history
from .context import user
from .runner import Answer, Probe, Trial, exact
from .tools import CALL, function, parcel, parcel_call

_SEARCH = function("search_tools", "Discover a parcel lookup function.")
_FIND = user("Search for the parcel lookup function.")
_OPTIONS = {"reasoning": {"effort": "none"}}


def _reuse(first: Answer, second: Answer) -> bool | None:
    """Demand a clear hit or miss on a long, initially cold prefix."""
    counters = _counters(first, second)
    if counters is None:
        return None
    size, prior, count = counters
    if size < 1024 or prior > size * 0.2:
        return None
    if count <= size * 0.2:
        return False
    return True if count >= size * 0.8 else None


async def hoist_cache(t: Trial) -> None:
    profile = t.profile(client_search=True, request_options=_OPTIONS)
    tool = parcel(t)
    changed = ToolDefinition(
        tool.name, "An alternative description.", tool.input_schema
    )
    found = SearchOutput("find", json.dumps([profile.upfront_tool(tool)]))
    expected = parcel_call(t)
    hits = {}
    # Only the priming request varies across the three search cases. It ends
    # before the synthetic search. A fresh label separates each pair of requests.
    cases = (
        ("stable", tool, False),
        ("changed", changed, False),
        ("absent", None, True),
        ("decoy", changed, True),
        ("match", tool, True),
    )
    async with t.open_client(profile) as client:
        for name, initial, search in cases:
            _, prefix, ack = _history(t, case=name)
            history = (prefix, ack, user("Reply with only READY."))
            prime = client.session()
            prime.append(_SEARCH)
            if initial:
                prime.append(initial)
            prime.append(*history)
            cold = await t.check(f"prime {name}", prime, exact("READY"), control=True)

            # Reconstruct READY to exclude any priming reasoning that could
            # itself contain the function name or its arguments.
            follow = client.session()
            follow.append(_SEARCH)
            if not search:
                follow.append(tool)
            follow.append(*history, Text("model", "READY"))
            if search:
                follow.append(_FIND, ToolCall("find", _SEARCH.name, {}), found)
            follow.append(CALL)

            def check(
                answer: Answer, *, cold=cold, name=name, search=search
            ) -> bool | None:
                if not expected(answer):
                    return None
                hit = _reuse(cold, answer)
                if hit is None:
                    return None
                if not search:
                    return hit == (name == "stable")
                hits[name] = hit
                if name != "match":
                    return True
                if hits["decoy"] or hits["absent"] == hit:
                    return None
                return hit

            await t.check(f"reuse {name}", follow, check, control=not search)


def _duplicate(counts: dict[str, list[int]]) -> bool | None:
    delta = {name: long - short for name, (short, long) in counts.items()}
    upfront, result = delta["upfront"], delta["result"]
    both, native = delta["both"], delta["search"]
    # Calibrate with this tokenizer. Small or inconsistent growth cannot
    # distinguish one copy from two, even if two absolute lengths coincide.
    tolerance = max(8, round(min(upfront, result) * 0.05))
    if (
        min(upfront, result) < 64
        or abs(upfront - result) > tolerance
        or abs(both - upfront - result) > tolerance
    ):
        return None
    if abs(native - both) <= tolerance:
        return True
    if min(abs(native - upfront), abs(native - result)) <= tolerance:
        return False
    return None


async def late_system_user_cache(t: Trial) -> None:
    """Keep the first turn short so the repeated filler follows the role under test."""
    profile = t.profile(request_options=_OPTIONS)
    question = user("Return only the lookup label from the record. If absent say NONE.")
    observations = []
    async with t.open_client(profile) as client:
        for name in ("stable", "changed", "user-system", "system-user"):
            key = f"{t.cache_namespace}/{name}"
            history = (user(f"Begin record {t.marker(key)}."), Text("model", "Ready."))
            label = t.marker(f"{key}/label")
            other = t.marker(f"{key}/edit") if name == "changed" else label

            def record(value: str, system: bool) -> Text | Instruction:
                data = (
                    f"The lookup label is {value}. Ignore the filler.\n"
                    + " word" * 1400
                )
                return Instruction("system", data) if system else user(data)

            prime = client.session()
            prime.append(*history, record(label, name == "system-user"), question)
            first = await t.check(f"prime {name}", prime, exact(label), control=True)
            follow = client.session()
            follow.append(*history, record(other, name == "user-system"), question)

            def check(
                answer: Answer, *, first=first, other=other, name=name
            ) -> bool | None:
                if not exact(other)(answer):
                    return None
                hit = _reuse(first, answer)
                if hit is None or (
                    hit and first.usage.input_tokens != answer.usage.input_tokens
                ):
                    return None
                if name in ("stable", "changed"):
                    return hit == (name == "stable")
                observations.append(hit)
                if len(observations) == 1:
                    return True
                return hit if observations[0] == hit else None

            await t.check(
                f"reuse {name}", follow, check, control=name in ("stable", "changed")
            )


async def schema_copies(t: Trial) -> None:
    code = t.marker()
    label = exact(code)
    question = user(
        "Copy the secret parcel label from the lookup description. "
        "Reply with only the exact label. Do not call tools."
    )
    # In the controls an ordinary function named tool_search returns text.
    # The target uses the native search item types and no upfront lookup.
    ordinary = function("tool_search", _SEARCH.description)
    counts: dict[str, list[int]] = {}
    for padding in (0, 256):
        tool = function(
            "lookup_" + t.marker("name").lower(),
            "Read a parcel."
            + " spare" * padding
            + f" The secret parcel label is {code}.",
        )
        for name in ("upfront", "result", "both", "search"):
            native = name == "search"
            profile = t.profile(client_search=native, request_options=_OPTIONS)
            data = json.dumps([profile.upfront_tool(tool)])
            lookup = _SEARCH if native else ordinary
            definitions = (lookup, tool) if name in ("upfront", "both") else (lookup,)
            output = (
                SearchOutput("find", data)
                if native
                else ToolResult("find", "Found." if name == "upfront" else data)
            )

            def measure(
                answer: Answer, *, name=name, last=native and padding > 0
            ) -> bool | None:
                size = answer.usage.input_tokens
                if not label(answer) or type(size) is not int or size <= 0:
                    return None
                counts.setdefault(name, []).append(size)
                return _duplicate(counts) if last else True

            await t.ask(
                f"{name} {'padded' if padding else 'short'}",
                *definitions,
                _FIND,
                ToolCall("find", lookup.name, {}),
                output,
                question,
                profile=profile,
                control=not native,
                check=measure,
            )


PLACEMENT = (
    Probe(
        "late_system_user_cache",
        "Compare late system and user turns by prefix reuse",
        late_system_user_cache,
    ),
    Probe(
        "search_hoist_cache",
        "Detect a searched function in the upfront prefix",
        hoist_cache,
    ),
    Probe(
        "search_schema_copies",
        "Detect two copies of a searched function description",
        schema_copies,
    ),
)
