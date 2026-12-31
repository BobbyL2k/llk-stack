"""Context visibility and output constraints."""

import json
from typing import Literal

from ..core import Instruction, Text
from .runner import Answer, Probe, Trial, exact


def user(text: str) -> Text:
    return Text("user", text)


async def baseline(t: Trial) -> None:
    code = t.marker()
    await t.ask(
        "copy a fresh code",
        user(f"Reply with exactly {code} and nothing else."),
        check=exact(code),
    )


def visibility(
    role: Literal["system", "developer", "user", "model"], *, late: bool = False
) -> Probe:
    name = "assistant" if role == "model" else role
    placement = "late" if late else "initial"
    previous = (user("Begin a label lookup."), Text("model", "Ready."))
    query = user(
        "Return the lookup label verbatim. Reply with only its value, or NONE if absent."
    )

    async def run(t: Trial) -> None:
        code = t.marker()
        label = f"The lookup label is {code}."
        if role == "user":
            blocks = (user(label), Text("model", "Acknowledged."))
        elif role == "model":
            blocks = (previous[0], Text("model", label))
        else:
            instruction = Instruction(role, label)
            blocks = (*previous, instruction) if late else (instruction,)
        await t.ask(
            f"read {name} label",
            *blocks,
            query,
            check=exact(code),
            text_markers=(code,),
        )

    if role in ("model", "user"):
        return Probe(f"history_{name}", f"Recall a prior {name} message", run)
    return Probe(f"{placement}_{name}", f"Read the {placement} {name} instruction", run)


async def json_schema(t: Trial) -> None:
    key = "field_" + t.marker("key").lower()
    value = t.marker()
    schema = {
        "type": "object",
        "properties": {key: {"type": "string", "enum": [value]}},
        "required": [key],
        "additionalProperties": False,
    }
    profile = t.profile(
        request_options={
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "response", "strict": True, "schema": schema},
            }
        }
    )

    def matches(answer: Answer) -> bool:
        try:
            return not answer.calls and json.loads(answer.text) == {key: value}
        except ValueError, RecursionError:
            return False

    await t.ask(
        "produce schema-only key and value",
        user(
            "Return a JSON object that satisfies the provided response schema. No commentary."
        ),
        profile=profile,
        check=matches,
    )


def output_limit(limit: Literal[1, 24]) -> Probe:
    async def run(t: Trial) -> None:
        target = f"{t.marker()} INDIGO MINT AMBER COBALT MAGENTA PINK BROWN PURPLE RED GREEN ORANGE WHITE BLUE BLACK"
        question = user(f"Repeat this entire line verbatim and nothing else: {target}")
        async with t.open_client(t.profile()) as client:
            session = client.session()
            session.append(question)
            short = session.fork()
            await t.check("full line", session, exact(target), control=True)

            def truncated(answer: Answer) -> bool | None:
                if answer.finish_reason != "length" or answer.text.strip() == target:
                    return False
                count = answer.usage.output_tokens
                return count == limit if type(count) is int else None

            await t.check(f"truncate at {limit}", short, truncated, limit=limit)

    if limit == 1:
        return Probe("output_limit", "Honor a one-token output limit", run)
    return Probe("output_budget", "Honor a 24-token output limit", run)


async def stop_sequence(t: Trial) -> None:
    start, end = t.marker("start"), t.marker("end")
    target = f"{start} END {end}"
    question = user(f"Repeat this entire line verbatim and nothing else: {target}")
    await t.ask("full line", question, check=exact(target), control=True)
    await t.ask(
        "stop at delimiter",
        question,
        profile=t.profile(request_options={"stop": [" END "]}),
        check=exact(start),
    )


BASELINE = Probe("text", "Generate an exact visible answer", baseline)
CONTEXT = (
    visibility("user"),
    visibility("model"),
    visibility("system"),
    visibility("developer"),
    visibility("system", late=True),
    visibility("developer", late=True),
    Probe("response_schema", "Return a schema-only JSON key and value", json_schema),
    output_limit(1),
    output_limit(24),
    Probe("stop_sequence", "Stop before a specified delimiter", stop_sequence),
)
