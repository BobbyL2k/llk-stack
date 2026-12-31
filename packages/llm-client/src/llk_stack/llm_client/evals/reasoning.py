"""Reasoning output controls and synthetic replay across different kinds of history."""

from typing import Literal

from ..core import Text, Thinking
from ..tools import ToolCall, ToolDefinition, ToolResult
from .context import user
from .runner import Probe, Trial, exact, thinking_field


def reasoning(mode: Literal["default", "effort", "template"]) -> Probe:
    async def run(t: Trial) -> None:
        a = 11 + int(t.marker("a"), 16) % 21
        b = 13 + int(t.marker("b"), 16) % 21
        question = user(f"What is {a} times {b}? Reply with only the number.")
        correct = exact(str(a * b))
        for enabled in [True] if mode == "default" else [True, False]:
            options = {}
            if mode == "effort":
                options = {"reasoning_effort": "high" if enabled else "no_think"}
            elif mode == "template":
                options = {"chat_template_kwargs": {"enable_thinking": enabled}}
            await t.ask(
                "separate reasoning" if enabled else "suppress reasoning",
                question,
                profile=t.profile(request_options=options),
                check=lambda r, expected=enabled: (
                    correct(r) and bool(thinking_field(r)) == expected
                ),
            )

    description = {
        "default": "Return reasoning separately by default",
        "effort": "Switch reasoning with high and no_think",
        "template": "Switch reasoning with enable_thinking",
    }
    return Probe(f"reasoning_{mode}", description[mode], run)


def replay(
    key: Literal[
        "reasoning",
        "reasoning_content",
        "content",
        "summary",
        "content_only",
        "thinking",
    ],
    *,
    context: Literal["text", "tool", "declared"] = "text",
    toggle: Literal["preserve_thinking", "preserved_thinking"] | None = None,
) -> Probe:
    async def run(t: Trial) -> None:
        profile = t.profile(reasoning_field=key)
        control = t.marker("visible")
        code = t.marker()
        stock = ToolDefinition(
            "stock",
            "Look up inventory by SKU.",
            {"type": "object", "properties": {}, "additionalProperties": False},
        )
        if context == "tool":
            before = (
                stock,
                user(
                    "Check stock once. Return the warehouse code from before the lookup and the stock level, separated by a single space. If no code is given use UNKNOWN. No other text."
                ),
            )
            after = (
                ToolCall("call_1", "stock", {}),
                ToolResult(
                    "call_1",
                    "17 units. Use the warehouse code from before the tool call. Do not call again.",
                ),
            )
            suffix = " 17"
        else:
            request = user("Assign a warehouse code for this order.")
            before = (stock, request) if context == "declared" else (request,)
            after = (
                Text("model", "Assignment complete."),
                user(
                    "Which warehouse code did you assign? Copy only its exact value. If no code is on record, reply UNKNOWN."
                ),
            )
            suffix = ""
        # Some tool templates format prior assistant content differently if
        # thinking is omitted. Match the target's field layout in both controls.
        controls = (
            (Thinking("The assignment is complete."),) if context != "text" else ()
        )
        await t.ask(
            "no injected code",
            *before,
            *controls,
            *after,
            profile=profile,
            control=True,
            check=exact("UNKNOWN" + suffix),
        )
        await t.ask(
            "ordinary text code",
            *before,
            *controls,
            Text("model", f"The warehouse code is {control}."),
            *(after if context == "tool" else after[1:]),
            profile=profile,
            control=True,
            check=exact(control + suffix),
        )
        history = (
            *before,
            Thinking(
                f"The warehouse code is {code}. Use this when reporting inventory."
            ),
            *after,
        )
        if toggle:
            for enabled in (True, False):
                await t.ask(
                    f"{toggle}={enabled}",
                    *history,
                    profile=t.profile(
                        reasoning_field=key,
                        request_options={"chat_template_kwargs": {toggle: enabled}},
                    ),
                    check=exact((code if enabled else "UNKNOWN") + suffix),
                )
        else:
            await t.ask(
                f"read code only in {key}",
                *history,
                profile=profile,
                check=exact(code + suffix),
            )

    # Vary the field name or template flag without changing the test codes.
    group = f"replay_{context}_reasoning_content"
    if toggle:
        return Probe(
            toggle, f"Toggle text-turn recall with {toggle}", run, marker_group=group
        )
    field = "content without an empty summary" if key == "content_only" else key
    description = (
        f"Recall {field} with an unused tool declared"
        if context == "declared"
        else f"Recall {field} from a {context} turn"
    )
    return Probe(f"replay_{context}_{key}", description, run, marker_group=group)


REASONING = (
    reasoning("default"),
    reasoning("effort"),
    reasoning("template"),
    replay("reasoning", context="text"),
    replay("reasoning_content", context="text"),
    replay("reasoning", context="declared"),
    replay("reasoning_content", context="declared"),
    replay("reasoning", context="tool"),
    replay("reasoning_content", context="tool"),
    replay("reasoning_content", toggle="preserve_thinking"),
    replay("reasoning_content", toggle="preserved_thinking"),
)
