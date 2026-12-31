"""Discover functions through ordinary tool results, without native search."""

from ..tools import ToolCall, ToolDefinition, ToolReferenceResult, ToolResult
from .cache import _history, _reuse
from .runner import Answer, Probe, Trial, exact
from .tools import (
    _FIND,
    _PROMPT,
    _QUESTION,
    _lookup,
    calls,
    late_result,
    parcel_argument,
    reference_visibility,
)


def _profile(t: Trial, tool: ToolDefinition):
    return t.profile(
        tool_loading_policy="client", deferred_tools=frozenset({tool.name})
    )


async def visibility(t: Trial) -> None:
    await reference_visibility(t, client=True)


async def invoke(t: Trial, *, typed: bool = False) -> None:
    tool = _lookup(t)
    key, token = parcel_argument(t)
    args: dict = {key: token}
    if typed:
        args.update(count=7, active=True, code="007")
        schema = tool.input_schema
        schema["properties"].update(
            count={"type": "integer"},
            active={"type": "boolean"},
            code={"type": "string"},
        )
        schema["required"] = list(args)
        tool = ToolDefinition(
            tool.name,
            f"The parcel lookup function. The access token is {token}. "
            'Also pass count as integer 7, active as boolean true and code as string "007".',
            schema,
        )

    def expected(answer: Answer) -> bool:
        return (
            bool(calls({tool.name: args})(answer))
            and answer.calls[0].id != "find"
            and all(
                type(answer.calls[0].arguments[k]) is type(v) for k, v in args.items()
            )
        )

    history = (_FIND, tool, _PROMPT, ToolCall("find", _FIND.name, {}))
    await t.ask(
        "call eager function",
        *history,
        ToolResult("find", tool.name),
        check=expected,
        control=True,
    )
    await t.ask(
        "call expanded function",
        *history,
        ToolReferenceResult("find", (tool.name,)),
        profile=_profile(t, tool),
        check=expected,
    )


async def types(t: Trial) -> None:
    await invoke(t, typed=True)


async def cache(t: Trial, *, read: bool = False) -> None:
    tool = _lookup(t)
    key, token = parcel_argument(t)
    _, prefix, ack = _history(t)
    async with t.open_client(_profile(t, tool)) as client:
        session = client.session()
        session.append(_FIND, prefix, ack, _QUESTION if read else _PROMPT)
        first = await t.check(
            "request discovery", session, calls({_FIND.name: {}}), control=True
        )
        session.append(tool, ToolReferenceResult(first.calls[0].id, (tool.name,)))

        def reused(answer: Answer) -> bool | None:
            if read:
                return _reuse(first, answer) if exact(token)(answer) else None
            if (
                not calls({tool.name: {key: token}})(answer)
                or answer.calls[0].id == first.calls[0].id
            ):
                return None
            return _reuse(first, answer)

        await t.check(
            "reuse prefix on description read"
            if read
            else "reuse prefix on discovered call",
            session,
            reused,
        )


async def visibility_cache(t: Trial) -> None:
    await cache(t, read=True)


CLIENT_TOOLS = (
    Probe("client_visibility", "Read a client-expanded tool description", visibility),
    Probe("client_call", "Call a client-expanded tool", invoke),
    late_result(client=True),
    Probe("client_types", "Preserve argument types on a client-expanded call", types),
    Probe(
        "client_visibility_cache",
        "Reuse the prefix while reading a client-expanded description",
        visibility_cache,
    ),
    Probe("client_cache", "Reuse the prefix while loading a tool on the client", cache),
)
