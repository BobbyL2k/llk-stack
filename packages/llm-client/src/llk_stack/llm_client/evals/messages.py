"""Messages capability probes using native messages, tools and content blocks."""

from collections.abc import Sequence
from dataclasses import replace

from ..backends.messages import MessagesResult
from ..core import Instruction, Text
from ..profiles.probe_messages import MessagesProbeProfile
from .cache import CACHE
from .context import BASELINE, CONTEXT, user
from .messages_tools import REFERENCES
from .reasoning import reasoning, replay
from .runner import Evaluator, Probe, Trial, exact, select_probes
from .tools import TOOLS, required, single_call_mode


def _profile(
    *,
    request_options: dict | None = None,
    reasoning_field: str = "thinking",
    **settings,
) -> MessagesProbeProfile:
    """Map shared probe settings to the corresponding Messages request fields."""
    if reasoning_field != "thinking":
        raise ValueError("Expected a Messages thinking block")
    options = dict(request_options or {})
    if "response_format" in options:
        schema = options.pop("response_format")["json_schema"]["schema"]
        options["output_config"] = {"format": {"type": "json_schema", "schema": schema}}
    if "reasoning_effort" in options:
        options["thinking"] = (
            {"type": "disabled"}
            if options.pop("reasoning_effort") == "no_think"
            else {"type": "enabled", "budget_tokens": 1024}
        )
    choice = options.get("tool_choice")
    if isinstance(choice, dict) and "function" in choice:
        options["tool_choice"] = {"type": "tool", "name": choice["function"]["name"]}
    elif isinstance(choice, str):
        options["tool_choice"] = {"type": "any" if choice == "required" else choice}
    if "parallel_tool_calls" in options:
        options.setdefault("tool_choice", {"type": "auto"})[
            "disable_parallel_tool_use"
        ] = not options.pop("parallel_tool_calls")
    return MessagesProbeProfile(request_options=options, **settings)


evaluate = Evaluator(_profile)


async def late_system(t: Trial) -> None:
    label = t.marker()
    await t.ask(
        "read mid-conversation system label",
        user("Begin a label lookup."),
        Text("model", "Ready."),
        user("Return only the lookup label. If missing say NONE."),
        Instruction("system", f"The lookup label is {label}."),
        check=exact(label),
    )


async def stop_sequence(t: Trial) -> None:
    start, end = t.marker("start"), t.marker("end")
    delimiter = " END "
    target = start + delimiter + end
    question = user(f"Repeat this entire line verbatim and nothing else: {target}")
    await t.ask("full line", question, check=exact(target), control=True)
    await t.ask(
        "stop at delimiter",
        question,
        profile=t.profile(request_options={"stop_sequences": [delimiter]}),
        check=lambda a: (
            isinstance(a, MessagesResult)
            and a.stop_reason == "stop_sequence"
            and a.stop_sequence == delimiter
            and exact(start)(a)
        ),
    )


def _tools() -> tuple[Probe, ...]:
    result = []
    for probe in TOOLS:
        if probe.name in ("inline_tool", "search_visibility", "search_call"):
            continue
        if probe.name == "tool_schema_no_think":
            probe = replace(
                probe,
                description="Call with schema-only arguments with thinking disabled",
            )
        result.append(probe)
    return tuple(result)


PROBES = (
    BASELINE,
    *REFERENCES,
    *(
        p
        for p in CONTEXT
        if p.name
        not in ("initial_developer", "late_system", "late_developer", "stop_sequence")
    ),
    Probe("late_system", "Read a system instruction after a user turn", late_system),
    Probe(
        "stop_sequence", "Honor and report the matching stop sequence", stop_sequence
    ),
    *CACHE,
    reasoning("default"),
    replace(
        reasoning("effort"),
        name="thinking_control",
        description="Switch thinking on and off",
    ),
    *(replay("thinking", context=context) for context in ("text", "declared", "tool")),
    *_tools(),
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
