"""Behavioral probes over the Responses client and its native, ordered items."""

import json
from collections.abc import Sequence
from dataclasses import replace
from functools import partial
from typing import Literal

from ..core import Text
from ..profiles.probe import SearchOutput
from ..profiles.probe_responses import ResponsesProbeProfile, SearchCall
from ..tools import ToolDefinition, ToolResult
from .cache import CACHE, _history, _hit, tool_cache
from .context import BASELINE, CONTEXT, user
from .reasoning import reasoning, replay
from .responses_placement import PLACEMENT
from .runner import (
    Answer,
    Evaluator,
    Probe,
    Trial,
    exact,
    select_probes,
    thinking_field,
)
from .tools import (
    CALL,
    TOOLS,
    calls,
    function,
    pair,
    parcel,
    parcel_call,
    round_trip,
    search,
)


def _profile(
    *, request_options: dict | None = None, **settings
) -> ResponsesProbeProfile:
    """Express the shared schema, choice and effort tests on the Responses wire."""
    options = dict(request_options or {})
    if settings.get("reasoning_field") == "content_only":
        settings.update(reasoning_field="content", omit_empty_reasoning_summary=True)
    if "response_format" in options:
        schema = options.pop("response_format")["json_schema"]
        options["text"] = {"format": {"type": "json_schema", **schema}}
    if "reasoning_effort" in options:
        effort = options.pop("reasoning_effort")
        options["reasoning"] = {"effort": "none" if effort == "no_think" else effort}
    choice = options.get("tool_choice")
    if isinstance(choice, dict) and "function" in choice:
        options["tool_choice"] = {
            "type": "function",
            "name": choice["function"]["name"],
        }
    return ResponsesProbeProfile(request_options=options, **settings)


evaluate = Evaluator(_profile)


async def instructions(t: Trial) -> None:
    label = t.marker()
    await t.ask(
        "read instructions label",
        user(
            "Return only the reference label supplied in your instructions. Use NONE if absent."
        ),
        profile=t.profile(
            request_options={"instructions": f"The reference label is {label}."}
        ),
        check=exact(label),
    )


def continuation(*, by_id: bool) -> Probe:
    async def run(t: Trial) -> None:
        label = t.marker()
        first = user(
            f"Keep the reference label {label} for the next turn. Reply only READY."
        )
        follow = user(
            "Return only the previous reference label. If none was given return NONE."
        )
        for use_id in [False, True] if by_id else [False]:
            async with t.open_client(
                t.profile(use_previous_response_id=use_id)
            ) as client:
                session = client.session()
                session.append(first)
                await t.check(
                    "acknowledge label", session, exact("READY"), control=True
                )
                session.append(follow)
                await t.check(
                    "recall via previous_response_id"
                    if use_id
                    else "recall via full item replay",
                    session,
                    exact(label),
                    control=by_id and not use_id,
                )

    return Probe(
        "previous_response_id" if by_id else "item_replay",
        "Continue using only the previous response ID"
        if by_id
        else "Continue by replaying output items",
        run,
        marker_group="item_replay",
    )


async def summary(t: Trial) -> None:
    a, b = 13 + int(t.marker("a"), 16) % 17, 12 + int(t.marker("b"), 16) % 23
    task = user(f"What is {a} times {b}? Reply with only the number.")
    correct = exact(str(a * b))
    for enabled in (False, True):
        channel = "reasoning.summary" if enabled else "reasoning.content"
        await t.ask(
            f"answer with {channel}",
            task,
            profile=t.profile(
                request_options={
                    "reasoning": {"summary": "auto" if enabled else "none"}
                }
            ),
            control=not enabled,
            check=lambda r, expected=channel: (
                correct(r) and thinking_field(r) == expected
            ),
        )


async def single_call_mode(t: Trial) -> None:
    a, b = pair(t)
    blocks = (
        function(a.name, "Read the warehouse temperature."),
        function(b.name, "Read the warehouse humidity."),
        user(
            "Check current warehouse temperature and humidity. Call both functions now in one response with no arguments. Call each once."
        ),
    )
    await t.ask(
        "request both",
        *blocks,
        check=calls({a.name: {}, b.name: {}}),
        control=True,
        profile=t.profile(request_options={"parallel_tool_calls": True}),
    )
    await t.ask(
        "allow only one call",
        *blocks,
        profile=t.profile(request_options={"parallel_tool_calls": False}),
        check=lambda r: calls({a.name: {}})(r) or calls({b.name: {}})(r),
    )


async def required(t: Trial) -> None:
    f = function(
        "check_" + t.marker("function").lower(), "Read the warehouse humidity."
    )
    label = t.marker()
    blocks = (f, user(f"Reply only with {label}. Do not invoke any functions."))
    await t.ask("answer without invoking", *blocks, check=exact(label), control=True)
    await t.ask(
        "force a function call",
        *blocks,
        profile=t.profile(request_options={"tool_choice": "required"}),
        check=calls({f.name: {}}),
    )


async def mixed_tools(t: Trial) -> None:
    stock = function("stock_" + t.marker("stock").lower(), "Read stock.")
    f = parcel(t)
    inline = t.profile(inline_tools=frozenset({f.name}))
    history = (user("Begin a parcel lookup."), Text("model", "Ready."), f, CALL)
    expected = parcel_call(t)
    await t.ask("both available upfront", stock, *history, check=expected, control=True)
    await t.ask(
        "only late function", *history, profile=inline, check=expected, control=True
    )
    await t.ask(
        "late function alongside upfront function",
        stock,
        *history,
        profile=inline,
        check=expected,
    )


def client_search(mode: Literal["initiate", "result", "cache"]) -> Probe:
    async def run(t: Trial) -> None:
        goal = t.marker("goal")
        lookup = ToolDefinition(
            "search_tools",
            "Discover a parcel lookup function.",
            {
                "type": "object",
                "properties": {"goal": {"type": "string", "enum": [goal]}},
                "required": ["goal"],
                "additionalProperties": False,
            },
        )
        prompt = user(
            "Find the parcel lookup function. Call the tool search once, using its single required argument with the only permitted value. "
            "After discovery, call the parcel lookup with the required argument and its sole permitted value. "
            "After the lookup reply only with the returned shipment code."
        )
        expected = calls({lookup.name: {"goal": goal}})
        if mode == "initiate":
            await t.ask(
                "ordinary search function", lookup, prompt, check=expected, control=True
            )

        profile = t.profile(client_search=True)
        async with t.open_client(profile) as client:
            session = client.session()
            session.append(lookup)
            if mode == "cache":
                _, prefix, ack = _history(t)
                session.append(prefix, ack)
            session.append(prompt)
            first = await t.check(
                "client tool_search_call",
                session,
                lambda r: expected(r) and isinstance(r.calls[0], SearchCall),
                control=mode != "initiate",
            )
            if mode == "initiate":
                return
            found = json.dumps([profile.upfront_tool(parcel(t))])
            session.append(SearchOutput(first.calls[0].id, found))

            def hit(r: Answer) -> bool | None:
                return _hit(first, r) if parcel_call(t)(r) else None

            second = await t.check(
                "reuse the prefix when calling the discovered function"
                if mode == "cache"
                else "call the newly discovered function",
                session,
                hit if mode == "cache" else parcel_call(t),
                control=mode == "result",
            )
            if mode == "result":
                code = t.marker()
                session.append(
                    ToolResult(second.calls[0].id, json.dumps({"code": code}))
                )
                await t.check(
                    "copy the discovered function result", session, exact(code)
                )

    description = {
        "initiate": "Request a native client-executed tool search",
        "result": "Follow a real search through to a function result",
        "cache": "Reuse a long prefix when a real search loads a function",
    }
    return Probe(f"search_{mode}", description[mode], run)


def _tools() -> tuple[Probe, ...]:
    result = []
    for probe in TOOLS:
        if probe.name == "tool_schema_no_think":
            probe = replace(
                probe,
                name="tool_schema_none",
                description="Call with schema-only arguments under reasoning.effort none",
            )
        elif probe.name == "inline_tool":
            probe = replace(
                probe,
                name="additional_tools",
                description="Call a function in a later additional_tools item",
            )
        elif probe.name in ("search_call", "search_visibility"):
            probe = search(probe.name == "search_call", responses=True)
        result.append(probe)
    return tuple(result)


PROBES = (
    BASELINE,
    *(p for p in CONTEXT if p.name != "stop_sequence"),
    Probe("instructions", "Read the top-level instructions field", instructions),
    continuation(by_id=False),
    continuation(by_id=True),
    *CACHE,
    tool_cache("first"),
    tool_cache("inline"),
    client_search("cache"),
    *PLACEMENT,
    reasoning("default"),
    replace(reasoning("effort"), description="Switch reasoning with high and none"),
    Probe("reasoning_summary", "Switch from reasoning content to summary", summary),
    *(
        replay(key, context=context)
        for context in ("text", "declared", "tool")
        for key in ("content", "content_only", "summary")
    ),
    *_tools(),
    client_search("initiate"),
    client_search("result"),
    Probe(
        "additional_tools_mixed",
        "Call a late function alongside an upfront function",
        mixed_tools,
        marker_group="additional_tools",
    ),
    Probe(
        "additional_tool_result",
        "Complete a call to a newly added function",
        partial(round_trip, late=True),
    ),
    Probe(
        "tool_choice_required", "Require a call despite a request for text", required
    ),
    Probe(
        "parallel_tool_calls",
        "Limit a parallel request to a single call",
        single_call_mode,
    ),
)


def select(names: Sequence[str] = ()) -> tuple[Probe, ...]:
    return select_probes(PROBES, names)
