"""Measure what the model can use before and after a client returns tool references."""

import json
from typing import Literal

from ..backends.messages import Messages
from ..core import Text
from ..profiles.messages import ToolReferenceResult
from ..tools import ToolCall, ToolDefinition, ToolResult
from .cache import _history, _placement, _reuse
from .context import user
from .runner import Answer, Probe, Trial, exact
from .tools import LIST, calls, function, inventory, parcel_argument

_FIND = function("search_tools", "Discover the parcel lookup function.")
_QUESTION = user(
    "Search for the parcel lookup. After the search, copy the access token from the "
    "parcel lookup description. If no token is available reply NONE. "
    "Do not call the lookup. Return only the token or NONE."
)
_PROMPT = user(
    "Use the search function once with no arguments to discover the parcel lookup. "
    "After discovery, call that lookup once with the exact access token specified in "
    "its description. After the lookup reply only with the returned shipment code."
)
_NO_THINK = {"thinking": {"type": "disabled"}}


def _lookup(t: Trial, padding: int = 0, *, name_key: str = "name") -> ToolDefinition:
    # Do not put the value in an enum. A constrained decoder could supply it even
    # if the prompt omitted the definition and only the tool grammar changed.
    key, token = parcel_argument(t)
    return ToolDefinition(
        "lookup_" + t.marker(name_key).lower(),
        "The parcel lookup function."
        + " spare" * padding
        + f" The access token is {token}. Pass it as the sole argument.",
        {
            "type": "object",
            "properties": {key: {"type": "string"}},
            "required": [key],
            "additionalProperties": False,
        },
    )


async def reference_visibility(t: Trial) -> None:
    tool = _lookup(t)
    _, token = parcel_argument(t)
    profile = t.profile(deferred_tools=frozenset({tool.name}))
    history = (_FIND, tool, _QUESTION, ToolCall("find", _FIND.name, {}))
    plain = ToolResult("find", tool.name)
    await t.ask(
        "read eager description", *history, plain, check=exact(token), control=True
    )
    await t.ask(
        "name alone does not reveal the token",
        *history,
        plain,
        profile=profile,
        check=exact("NONE"),
        control=True,
        text_markers=(token,),
    )
    await t.ask(
        "read referenced description",
        *history,
        ToolReferenceResult("find", (tool.name,)),
        profile=profile,
        check=exact(token),
    )


async def reference_selection(t: Trial) -> None:
    a, b = t.marker("first"), t.marker("second")
    left = function("red_" + t.marker("red").lower(), f"The service label is {a}.")
    right = function("blue_" + t.marker("blue").lower(), f"The service label is {b}.")
    history = (
        _FIND,
        left,
        right,
        user(
            "Search the catalog once. Report all service labels in the available function descriptions. "
            "Return the labels alone, separated by a space. Do not call any further tools."
        ),
        ToolCall("find", _FIND.name, {}),
    )
    profile = t.profile(deferred_tools=frozenset({left.name, right.name}))

    def both(answer: Answer) -> bool:
        return not answer.calls and sorted(answer.text.split()) == sorted((a, b))

    await t.ask(
        "read both eager labels",
        *history,
        ToolResult("find", "Found."),
        check=both,
        control=True,
    )
    for step, names, check in (
        ("first alone", (left.name,), exact(a)),
        ("second alone", (right.name,), exact(b)),
        ("both references", (right.name, left.name), both),
    ):
        await t.ask(
            step,
            *history,
            ToolReferenceResult("find", names),
            profile=profile,
            check=check,
        )


def _long_lookup(t: Trial, search: Answer) -> ToolDefinition:
    # Templates have different fixed costs. Target at most 20% shared input
    # before loading and still check the actual token counts when scoring.
    size = (search.usage.input_tokens or 0) + (search.usage.output_tokens or 0)
    padding = min(4096, max(1400, 4 * size))
    return _lookup(t, padding, name_key=f"cache/{t.cache_namespace}")


def discovery(
    mode: Literal["result", "cache", "late_cache", "continuation_cache"],
) -> Probe:
    late = mode in ("late_cache", "continuation_cache")
    on_load = mode in ("cache", "late_cache")
    after_load = mode == "continuation_cache"

    async def run(t: Trial) -> None:
        key, token = parcel_argument(t)
        tool = None if late else _lookup(t)
        if tool is None:
            profile = t.profile(
                late_tools="defer", request_options=_NO_THINK if after_load else {}
            )
        else:
            profile = t.profile(deferred_tools=frozenset({tool.name}))
            await t.ask(
                "both tools visible when eager",
                _FIND,
                tool,
                LIST,
                check=inventory(_FIND, tool),
                control=True,
            )
            await t.ask(
                "only search visible before discovery",
                _FIND,
                tool,
                LIST,
                profile=profile,
                check=exact(_FIND.name),
            )
        async with t.open_client(profile) as client:
            if not isinstance(client, Messages):
                raise TypeError("Expected a Messages client")
            session = client.session()
            session.append(_FIND)
            if tool is not None:
                session.append(tool)
            if on_load:
                _, prefix, ack = _history(t)
                session.append(prefix, ack)
            session.append(_PROMPT)
            first = await t.check(
                "request discovery", session, calls({_FIND.name: {}}), control=True
            )
            if tool is None:
                tool = _long_lookup(t, first) if after_load else _lookup(t)
                session.append(tool)
            search_id = first.calls[0].id
            session.append(ToolReferenceResult(search_id, (tool.name,)))
            expected = calls({tool.name: {key: token}})

            def check(answer: Answer) -> bool | None:
                if not expected(answer) or answer.calls[0].id == search_id:
                    return None if on_load else False
                return _reuse(first, answer) if on_load else True

            second = await t.check(
                "call referenced tool and reuse the search prefix"
                if on_load
                else "call referenced tool",
                session,
                check,
                control=after_load,
            )
            if on_load:
                return
            code = t.marker("shipment")
            session.append(ToolResult(second.calls[0].id, code))
            if not after_load:
                await t.check("return shipment code", session, exact(code))
                return

            def reuse_lookup(answer: Answer) -> bool | None:
                initial = first.usage.input_tokens
                loaded = second.usage.input_tokens
                if (
                    not exact(code)(answer)
                    or initial is None
                    or initial <= 0
                    or loaded is None
                    or loaded - initial < 1024
                    or initial > loaded * 0.2
                ):
                    return None
                return _reuse(second, answer)

            await t.check(
                "return shipment code and reuse lookup", session, reuse_lookup
            )

    descriptions = {
        "result": "Complete a real lookup via a tool reference",
        "cache": "Load a deferred tool on a real search and reuse the prefix",
        "late_cache": "Declare and load a new tool after search with prefix reuse",
        "continuation_cache": "Reuse the loaded definition after returning a lookup result",
    }
    return Probe(f"reference_{mode}", descriptions[mode], run)


async def reference_prefix(t: Trial) -> None:
    """Does a reference still match a prefix that never contained the tool?"""
    key, token = parcel_argument(t)
    tool = _lookup(t)
    decoy = ToolDefinition(tool.name, "A different description.", tool.input_schema)
    eager = t.profile(request_options=_NO_THINK)
    deferred = t.profile(
        deferred_tools=frozenset({tool.name}), request_options=_NO_THINK
    )
    expected = calls({tool.name: {key: token}})
    hits = {}
    for name, initial in (
        ("stable", tool),
        ("changed", decoy),
        ("absent", None),
        ("decoy", decoy),
        ("match", tool),
    ):
        control = name in ("stable", "changed")
        _, prefix, ack = _history(t, case=name)
        history = (prefix, ack, user("Reply with only READY."))
        tools = (_FIND, initial) if initial else (_FIND,)
        cold = await t.ask(
            f"prime {name}",
            *tools,
            *history,
            profile=eager,
            check=exact("READY"),
            control=True,
        )

        def check(answer: Answer, *, cold=cold, name=name) -> bool | None:
            if not expected(answer) or answer.calls[0].id == "find":
                return None
            return _placement(name, cold, answer, hits, expected="absent")

        # Keep identical search history across cases. No priming reasoning is replayed.
        result = (
            ToolResult("find", tool.name)
            if control
            else ToolReferenceResult("find", (tool.name,))
        )
        await t.ask(
            f"reuse {name}",
            _FIND,
            tool,
            *history,
            Text("model", "READY"),
            _PROMPT,
            ToolCall("find", _FIND.name, {}),
            result,
            profile=eager if control else deferred,
            check=check,
            control=control,
        )


async def reference_cost(t: Trial) -> None:
    """Compare token growth with an eager definition, a hidden one and a loaded one."""
    _, token = parcel_argument(t)
    counts: dict[str, list[int]] = {}
    exposed = False
    for padding in (0, 256):
        # The two routes may share one engine. Isolate the short prompts too.
        tool = _lookup(t, padding, name_key=f"cost/{t.cache_namespace}")
        for name in ("eager", "hidden", "loaded"):
            profile = t.profile(
                deferred_tools=frozenset()
                if name == "eager"
                else frozenset({tool.name}),
                request_options=_NO_THINK,
            )
            result = (
                ToolReferenceResult("find", (tool.name,))
                if name == "loaded"
                else ToolResult("find", tool.name)
            )

            def measure(answer: Answer, *, name=name) -> bool | None:
                nonlocal exposed
                # An eager rendering is evidence too. Finish the cost comparison
                # when the hidden control reveals the exact description token.
                if name == "hidden" and exact(token)(answer):
                    exposed = True
                elif not exact("NONE" if name == "hidden" else token)(answer):
                    return False
                size = answer.usage.input_tokens
                if type(size) is not int or size <= 0:
                    return None
                counts.setdefault(name, []).append(size)
                if name != "loaded" or len(counts[name]) != 2:
                    return True
                eager, hidden, loaded = (
                    b - a for a, b in (counts[k] for k in ("eager", "hidden", "loaded"))
                )
                if eager < 64:
                    return None
                return (
                    not exposed
                    and hidden == 0
                    and abs(loaded - eager) <= max(8, round(0.05 * eager))
                )

            await t.ask(
                f"{name} {'padded' if padding else 'short'}",
                _FIND,
                tool,
                _QUESTION,
                ToolCall("find", _FIND.name, {}),
                result,
                profile=profile,
                check=measure,
                control=name == "eager",
            )


async def dispatch_cache(t: Trial) -> None:
    """Control for routes where the application has to implement discovery."""
    tool = _lookup(t)
    key, token = parcel_argument(t)
    dispatch = ToolDefinition(
        "invoke_tool",
        "Run one discovered function by name with its argument object.",
        {
            "type": "object",
            "properties": {"name": {"type": "string"}, "arguments": {"type": "object"}},
            "required": ["name", "arguments"],
            "additionalProperties": False,
        },
    )
    profile = t.profile()
    _, prefix, ack = _history(t)
    async with t.open_client(profile) as client:
        session = client.session()
        session.append(
            _FIND,
            dispatch,
            prefix,
            ack,
            user(
                "First search once with no arguments for the parcel lookup. "
                "Then call the dispatcher once with the discovered name and argument object. "
                "Use the exact access token in the discovered description as the required argument value."
            ),
        )
        first = await t.check(
            "request catalog search", session, calls({_FIND.name: {}}), control=True
        )
        search_id = first.calls[0].id
        # No lookup declaration on either request. The application must validate
        # the nested call against its allowlist and schema before any execution.
        session.append(ToolResult(search_id, json.dumps(profile.tool(tool))))
        expected = calls(
            {dispatch.name: {"name": tool.name, "arguments": {key: token}}}
        )

        def check(answer: Answer) -> bool | None:
            if not expected(answer) or answer.calls[0].id == search_id:
                return None
            return _reuse(first, answer)

        await t.check("dispatch the returned schema with prefix reuse", session, check)


REFERENCES = (
    Probe(
        "reference_visibility",
        "Read a hidden description only via a tool reference",
        reference_visibility,
    ),
    Probe(
        "reference_selection",
        "Load only the selected definitions from a catalog",
        reference_selection,
    ),
    discovery("result"),
    discovery("cache"),
    discovery("late_cache"),
    discovery("continuation_cache"),
    Probe(
        "reference_prefix_cache",
        "Keep the referenced function out of the original prefix",
        reference_prefix,
    ),
    Probe(
        "reference_cost",
        "Pay for a single definition only after loading it",
        reference_cost,
    ),
    Probe(
        "dispatch_cache",
        "Reuse the prefix with an application-managed dispatcher",
        dispatch_cache,
    ),
)
