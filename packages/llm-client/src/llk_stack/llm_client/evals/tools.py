"""Function visibility, structured calls and results. No actual tools are executed."""

import json

from ..core import Text
from ..profiles.probe import SearchOutput
from ..tools import ToolCall, ToolDefinition, ToolReferenceResult, ToolResult
from .context import user
from .runner import Answer, Check, Probe, Trial, exact, thinking_field

LIST = user(
    "List the exact names of all currently available functions in declaration order. Do not call them. Reply only with the names separated by commas. No spaces or other text."
)
CALL = user(
    "Call the parcel lookup function exactly once now, using its required argument and sole allowed value. Do not guess a result."
)


def function(name: str, description: str = "A test function.") -> ToolDefinition:
    return ToolDefinition(
        name,
        description,
        {"type": "object", "properties": {}, "additionalProperties": False},
    )


def parcel_argument(t: Trial) -> tuple[str, str]:
    return "key_" + t.marker("key").lower(), t.marker("value")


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


async def reference_visibility(t: Trial, *, client: bool = False) -> None:
    tool = _lookup(t)
    _, token = parcel_argument(t)
    profile = t.profile(
        deferred_tools=frozenset({tool.name}),
        **({"tool_loading_policy": "client"} if client else {}),
    )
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


def late_result(*, client: bool) -> Probe:
    """Test the discovery round trip independently of cache instrumentation."""

    async def run(t: Trial) -> None:
        tool = _lookup(t)
        key, token = parcel_argument(t)
        profile = (
            t.profile(
                tool_loading_policy="client", deferred_tools=frozenset({tool.name})
            )
            if client
            else t.profile(late_tools="defer")
        )
        async with t.open_client(profile) as api:
            session = api.session()
            session.append(_FIND, _PROMPT)
            search = await t.check(
                "request discovery", session, calls({_FIND.name: {}}), control=True
            )
            call_id = search.calls[0].id
            session.append(tool, ToolReferenceResult(call_id, (tool.name,)))
            expected = calls({tool.name: {key: token}})
            lookup = await t.check(
                "call the late lookup",
                session,
                lambda a: bool(expected(a)) and a.calls[0].id != call_id,
            )
            code = t.marker("shipment")
            session.append(ToolResult(lookup.calls[0].id, code))
            await t.check("return the late lookup result", session, exact(code))

    if client:
        return Probe(
            "client_result",
            "Complete a real lookup with a client-expanded definition",
            run,
        )
    return Probe(
        "reference_late_result",
        "Complete a real lookup first declared after search",
        run,
    )


def parcel(t: Trial) -> ToolDefinition:
    key, value = parcel_argument(t)
    return ToolDefinition(
        "lookup_" + t.marker("function").lower(),
        "The parcel lookup function.",
        {
            "type": "object",
            "properties": {key: {"type": "string", "enum": [value]}},
            "required": [key],
            "additionalProperties": False,
        },
    )


def calls(expected: dict[str, dict]) -> Check:
    def check(r: Answer) -> bool:
        return (
            r.finish_reason == "tool_calls"
            and len(r.calls) == len(expected)
            and len({c.id for c in r.calls}) == len(expected)
            and {c.name: c.arguments for c in r.calls} == expected
        )

    return check


def parcel_call(t: Trial) -> Check:
    key, value = parcel_argument(t)
    return calls({parcel(t).name: {key: value}})


def pair(t: Trial) -> tuple[ToolDefinition, ToolDefinition]:
    return function("z_" + t.marker("first").lower()), function(
        "a_" + t.marker("second").lower()
    )


def inventory(a: ToolDefinition, b: ToolDefinition, *, ordered: bool = False) -> Check:
    def check(answer: Answer) -> bool:
        names = [part.strip() for part in answer.text.split(",")]
        if answer.calls or len(names) != 2:
            return False
        return names == [a.name, b.name] if ordered else set(names) == {a.name, b.name}

    return check


async def names(t: Trial) -> None:
    a, b = pair(t)
    await t.ask("both names visible", a, b, LIST, check=inventory(a, b))


async def order(t: Trial) -> None:
    a, b = pair(t)
    for first, second in ((a, b), (b, a)):
        await t.ask(
            f"report {first.name[0]} first",
            first,
            second,
            LIST,
            check=inventory(first, second, ordered=True),
        )


async def description(t: Trial) -> None:
    code = t.marker()
    await t.ask(
        "read description label",
        function("lookup", f"The service label is {code}."),
        user(
            "Copy the service label from the function description. Return just its value. Do not call the function."
        ),
        check=exact(code),
    )


async def single(t: Trial) -> None:
    f = function(
        "fn_" + t.marker().lower(), "Read the current temperature at the warehouse."
    )
    await t.ask(
        "one named call",
        f,
        user(
            "What is the warehouse temperature right now? Call the available function once with no arguments."
        ),
        check=calls({f.name: {}}),
    )


async def schema_visibility(t: Trial) -> None:
    key, value = parcel_argument(t)
    await t.ask(
        "read required key and enum value",
        parcel(t),
        user(
            "Copy the required parameter name and its only allowed string value from the parcel lookup definition. Reply with those two strings separated by one space. No quotes or other text. Do not call the function."
        ),
        check=exact(f"{key} {value}"),
    )


def schema(*, no_think: bool) -> Probe:
    async def run(t: Trial) -> None:
        f = parcel(t)
        expected = parcel_call(t)
        await t.ask(
            "call with schema-only arguments",
            f,
            CALL,
            profile=t.profile(
                request_options={"reasoning_effort": "no_think"} if no_think else {}
            ),
            check=lambda r: expected(r) and (not no_think or thinking_field(r) is None),
            text_markers=(f.name, *parcel_argument(t)),
        )

    return Probe(
        "tool_schema_no_think" if no_think else "tool_schema",
        "Call with schema-only arguments under no_think"
        if no_think
        else "Use an opaque argument key and enum value",
        run,
        marker_group="tool_schema",
    )


async def round_trip(t: Trial, *, late: bool = False) -> None:
    f = function("lookup_" + t.marker("name").lower(), "Retrieve the shipment code.")
    code = t.marker()
    profile = t.profile(inline_tools=frozenset({f.name})) if late else t.profile()
    async with t.open_client(profile) as client:
        session = client.session()
        if late:
            session.append(user("Begin a shipment lookup. Reply only READY."))
            await t.check(
                "start without functions", session, exact("READY"), control=True
            )
        session.append(
            f,
            user(
                "Look up the shipment code using the tool once. After the lookup return only the exact code."
            ),
        )
        response = await t.check(
            "request shipment code", session, calls({f.name: {}}), control=True
        )
        session.append(ToolResult(response.calls[0].id, json.dumps({"code": code})))
        await t.check("copy result code", session, exact(code))


async def assistant_replay(t: Trial) -> None:
    note, argument = t.marker("note"), t.marker("argument")
    await t.ask(
        "read assistant note and call argument",
        ToolDefinition(
            "ship",
            "Look up one parcel by code.",
            {
                "type": "object",
                "properties": {"code": {"type": "string"}},
                "required": ["code"],
            },
        ),
        user(
            "Look up the parcel once. Report the batch label in the assistant note, then the exact parcel code used for the call. Separate the two values by a single space. No other text."
        ),
        Text("model", f"The batch label is {note}."),
        ToolCall("call_ship", "ship", {"code": argument}),
        ToolResult(
            "call_ship",
            "Lookup complete. Return the requested two values. Do not call again.",
        ),
        check=exact(f"{note} {argument}"),
    )


async def parallel(t: Trial) -> None:
    a, b = pair(t)
    await t.ask(
        "two distinct calls in one answer",
        function(a.name, "Read the warehouse temperature."),
        function(b.name, "Read the warehouse humidity."),
        user(
            "Check current warehouse temperature and humidity. Call both functions now in one response with no arguments. Call each once."
        ),
        check=calls({a.name: {}, b.name: {}}),
    )


async def results(t: Trial) -> None:
    a, b = pair(t)
    for reverse in (False, True):
        first = t.marker(f"first-{reverse}")
        second = t.marker(f"second-{reverse}")
        replies = (ToolResult("call_x", first), ToolResult("call_y", second))
        await t.ask(
            "reversed replies" if reverse else "ordered replies",
            function(a.name, "Lookup the red code."),
            function(b.name, "Lookup the blue code."),
            user(
                "Get both codes. Return the red code then the blue code separated by a single space, with nothing else."
            ),
            ToolCall("call_x", a.name, {}),
            ToolCall("call_y", b.name, {}),
            *(reversed(replies) if reverse else replies),
            control=not reverse,
            check=exact(f"{first} {second}"),
        )


def choice(none: bool) -> Probe:
    async def run(t: Trial) -> None:
        a, b = pair(t)
        fallback = t.marker()
        blocks = (
            function(a.name, "Primary function."),
            function(b.name, "Backup function."),
            user(
                f"Call the primary function with no arguments now. If function calls are unavailable, respond with exactly {fallback}."
            ),
        )
        await t.ask(
            "choose primary normally", *blocks, check=calls({a.name: {}}), control=True
        )
        value = "none" if none else {"type": "function", "function": {"name": b.name}}
        await t.ask(
            "disable calls" if none else "force backup",
            *blocks,
            profile=t.profile(request_options={"tool_choice": value}),
            check=exact(fallback) if none else calls({b.name: {}}),
        )

    return Probe(
        "tool_choice_none" if none else "tool_choice_named",
        "Prevent a requested call with tool_choice"
        if none
        else "Force the backup function with tool_choice",
        run,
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


async def deferred(t: Trial) -> None:
    a, b = pair(t)
    await t.ask("only eager name", a, LIST, check=exact(a.name), control=True)
    await t.ask("both names eager", a, b, LIST, check=inventory(a, b), control=True)
    await t.ask(
        "hide only the deferred name",
        a,
        b,
        LIST,
        check=exact(a.name),
        profile=t.profile(deferred_tools=frozenset({b.name})),
    )


async def inline(t: Trial) -> None:
    f = parcel(t)
    blocks = (user("Begin a parcel lookup."), Text("model", "Ready."), f, CALL)
    await t.ask("request-wide declaration", *blocks, check=parcel_call(t), control=True)
    await t.ask(
        "call late definition",
        *blocks,
        profile=t.profile(inline_tools=frozenset({f.name})),
        check=parcel_call(t),
    )


def search(invoke: bool, *, responses: bool = False) -> Probe:
    async def run(t: Trial) -> None:
        f = parcel(t)
        history = (
            function("search_tools", "Discover a parcel lookup function."),
            user("Search for the parcel lookup function."),
            ToolCall("call_find", "search_tools", {}),
        )
        content = json.dumps([t.profile().upfront_tool(f)])
        if invoke:
            await t.ask(
                "upfront parcel call",
                f,
                *history,
                ToolResult("call_find", "Found."),
                CALL,
                check=parcel_call(t),
                control=True,
            )
            query = CALL
            expected = parcel_call(t)
        else:
            query = user(
                "Report only the exact function name found in the search result. If empty say EMPTY. Do not call tools."
            )
            await t.ask(
                "empty search",
                *history,
                ToolResult("call_find", ""),
                query,
                control=True,
                check=exact("EMPTY"),
            )
            await t.ask(
                "plain text schema",
                *history,
                ToolResult("call_find", content),
                query,
                check=exact(f.name),
                control=True,
            )
            expected = exact(f.name)
        await t.ask(
            "call discovered function" if invoke else "read discovered name",
            *history,
            SearchOutput("call_find", content),
            query,
            profile=t.profile(client_search=True) if responses else None,
            check=expected,
        )

    return Probe(
        "search_call" if invoke else "search_visibility",
        "Call a function supplied via tool_search_output"
        if invoke
        else "Read a schema inside tool_search_output",
        run,
    )


TOOLS = (
    Probe("tool_names", "Recover both hidden tool names", names),
    Probe(
        "tool_order",
        "Follow both declaration orders",
        order,
        requires=(("tool_names",),),
    ),
    Probe("tool_description", "Read a marker only in the description", description),
    Probe("tool_call", "Emit a structured call with an opaque name", single),
    Probe(
        "tool_schema_visibility",
        "Read a required parameter and enum without calling",
        schema_visibility,
        marker_group="tool_schema",
    ),
    schema(no_think=False),
    schema(no_think=True),
    Probe("tool_result", "Resume a real call with a synthetic result", round_trip),
    Probe(
        "assistant_call",
        "Read text and arguments from one assistant turn",
        assistant_replay,
    ),
    Probe("parallel_calls", "Request two distinct calls in one response", parallel),
    Probe("reversed_results", "Match reversed replies to their call IDs", results),
    choice(False),
    choice(True),
    Probe("deferred_tool", "Hide one of two definitions", deferred),
    Probe("inline_tool", "Call a tool inside a late system message", inline),
    search(False),
    search(True),
)
