"""Turn one route's findings into reviewable, production profile arguments."""

from collections.abc import Sequence
from dataclasses import dataclass

from .catalog import Transport
from .runner import Finding, Status

_PROFILE_NAMES = {
    "chat_completion": "ChatCompletionProfile",
    "responses": "ResponsesProfile",
    "messages": "MessagesProfile",
}
_CONTEXTS = ("text", "declared", "tool")
_CLIENT_CHECKS = ("client_visibility", "client_call", "client_types", "client_result")
_TOGGLES = ("preserve_thinking", "preserved_thinking")
_PREDECLARED = ("reference_visibility", "reference_selection", "reference_result")


def tuning_probes(transport: Transport) -> tuple[str, ...]:
    """Exercise profile choices and their controls without cache or storage probes."""
    if transport == "messages":
        return (
            "text",
            "tool_result",
            *_PREDECLARED,
            "reference_late_result",
        )
    if transport == "chat_completion":
        fields = ("reasoning_content", "reasoning")
        checks = _TOGGLES
    elif transport == "responses":
        fields = ("content", "content_only")
        checks = ("item_replay",)
    else:
        raise ValueError("Unknown transport")
    replay = (f"replay_{context}_{field}" for context in _CONTEXTS for field in fields)
    return ("text", "tool_result", *checks, *replay, *_CLIENT_CHECKS)


@dataclass(frozen=True)
class Recommendation:
    """None means the baseline failed. Settings are JSON-safe constructor kwargs."""

    settings: dict[str, object] | None
    notes: tuple[str, ...]


def profile_example(transport: Transport, settings: dict[str, object]) -> str:
    """Only render settings produced by recommend. No endpoint or model text is needed."""
    name = _PROFILE_NAMES[transport]
    args = "".join(f"    {key}={value!r},\n" for key, value in settings.items())
    return (
        f"from llk_stack.llm_client.profiles.{transport} import {name}\n\n"
        f"profile = {name}(\n{args})"
    )


def recommend(transport: Transport, findings: Sequence[Finding]) -> Recommendation:
    """Recommend only settings supported by repeated checks from this single route."""
    if transport not in _PROFILE_NAMES:
        raise ValueError("Unknown transport")
    results = {f.probe: f for f in findings}
    if len(results) != len(findings):
        raise ValueError("Use one survey from one route")
    baseline = results.get("text")
    if baseline is None or not baseline.attempts or baseline.status != Status.SUPPORTED:
        return Recommendation(
            None, ("No profile. Resolve the text baseline before tuning this route.",)
        )

    repeats = len(baseline.attempts)
    # Every selected repeat must agree. Missing, skipped and mixed outcomes
    # cannot grant a setting, and neither can a single successful sample.
    verified = {
        f.probe: f.status
        for f in findings
        if len(f.attempts) == repeats and repeats >= 2
    }
    passed = {name for name, status in verified.items() if status == Status.SUPPORTED}
    notes = []
    settings: dict[str, object] = {}
    if repeats < 2:
        notes.append("Defaults only. Use --repeat 2 or more before tuning settings.")
    elif len(results) == 1:
        notes.append(
            "Only the text baseline ran. Run the relevant feature probes before tuning."
        )
    if any(a.status == Status.ERROR for f in findings for a in f.attempts):
        notes.append(
            "Some probes errored. Resolve those errors before relying on the affected features."
        )

    if transport == "chat_completion":
        settings["instruction_policy"] = "strict"
        if {"initial_developer", "late_system", "late_developer"}.intersection(passed):
            notes.append(
                "Role recall tests visibility only. Keep strict instructions unless you verify role handling."
            )
        _chat_replay(settings, notes, results, passed)
    elif transport == "responses":
        settings["use_previous_response_id"] = False
        if "item_replay" in results and "item_replay" not in passed:
            notes.append(
                "Full input replay is unconfirmed. Inspect item_replay before relying on multi-turn history."
            )
        if "previous_response_id" in passed:
            notes.append(
                "ID continuation passed. Enable use_previous_response_id only if server storage is acceptable."
            )
        elif "previous_response_id" in results:
            notes.append(
                "ID continuation is unconfirmed. Keep full replay and check item_replay."
            )
        settings["omit_empty_reasoning_summary"] = _omit_summary(
            results, verified, notes
        )
    else:
        late = "reference_late_result" in passed
        settings["late_tools"] = "defer" if late else "reject"
        if late:
            notes.append(
                "reference_late_result passed. Append new tools after search and answer it with ToolReferenceResult."
            )
        elif any(name.startswith("reference_") for name in results):
            notes.append(
                "Keep late declarations disabled until reference_late_result passes repeatedly."
            )
        if passed.issuperset(_PREDECLARED):
            notes.append(
                "Predeclared hiding, selection and lookup passed. Use deferred_tools to select upfront names."
            )
        elif "reference_visibility" in results and "reference_visibility" not in passed:
            notes.append(
                "Predeclared hiding is unconfirmed. Inspect the name-only control before sending a deferred catalog."
            )
        elif any(name in results for name in _PREDECLARED):
            missing = ", ".join(name for name in _PREDECLARED if name not in passed)
            notes.append(
                f"Check predeclared tools separately. Still missing repeated passes for {missing}."
            )

    if transport != "messages":
        settings["tool_loading_policy"] = (
            "strict" if transport == "chat_completion" else "api"
        )
        if passed.issuperset(_CLIENT_CHECKS):
            settings["tool_loading_policy"] = "client"
            notes.append(
                "Client expansion passed visibility, call, types and round trip. Set deferred_tools explicitly to select names."
            )
        elif any(name.startswith("client_") for name in results):
            missing = ", ".join(name for name in _CLIENT_CHECKS if name not in passed)
            notes.append(
                f"Keep tools eager. Client expansion still needs repeated passes for {missing}."
            )

    if "tool_result" in results and "tool_result" not in passed:
        notes.append(
            "The eager tool_result check is unconfirmed. Check the call and its linked result before binding handlers."
        )
    if "tool_schema" in results and "tool_schema" not in passed:
        alternate = (
            "tool_schema_none" if transport == "responses" else "tool_schema_no_think"
        )
        if alternate in passed:
            notes.append(
                f"Only {alternate} verified the schema call repeatedly. Compare reasoning settings for tool turns."
            )
    return Recommendation(settings, tuple(notes))


def _chat_replay(
    settings: dict[str, object],
    notes: list[str],
    results: dict[str, Finding],
    passed: set[str],
) -> None:
    fields = ("reasoning_content", "reasoning")
    contexts = [
        context
        for context in _CONTEXTS
        if any(f"replay_{context}_{field}" in results for field in fields)
    ]
    settings["reasoning_field"] = None
    if not contexts and not passed.intersection(_TOGGLES):
        return
    for field in fields:
        if contexts and all(
            f"replay_{context}_{field}" in passed for context in contexts
        ):
            settings["reasoning_field"] = field
            notes.append(f"Replay via {field} passed for {', '.join(contexts)}.")
            if len(contexts) < len(_CONTEXTS):
                notes.append("Verify other histories before using this field for them.")
            return
    # The on/off comparison uses reasoning_content only, on plain text.
    if not contexts or contexts == ["text"]:
        for flag in _TOGGLES:
            if flag in passed:
                settings["reasoning_field"] = "reasoning_content"
                settings["request_options"] = {"chat_template_kwargs": {flag: True}}
                notes.append(
                    f"{flag} changed text replay with reasoning_content. Tool histories were not tested with this flag."
                )
                return
    elif passed.intersection(_TOGGLES):
        notes.append(
            "A preservation switch worked on text alone. Verify its effect on tool turns before enabling it globally."
        )
    notes.append(
        "No single replay field verified across the selected histories. Keep thinking in the ledger only. Compare the replay probes."
    )


def _omit_summary(
    results: dict[str, Finding], verified: dict[str, Status], notes: list[str]
) -> bool:
    # This switch applies to all content items. Require an improvement for
    # one matched pair and successful alternate replay in each selected context.
    selected = [
        f"replay_{context}_content"
        for context in _CONTEXTS
        if f"replay_{context}_content" in results
        or f"replay_{context}_content_only" in results
    ]
    if not selected:
        return False
    improves = any(
        verified.get(name) in (Status.NOT_OBSERVED, Status.REJECTED)
        for name in selected
    )
    if improves and all(
        verified.get(name + "_only") == Status.SUPPORTED for name in selected
    ):
        notes.append(
            "Content-only replay improved a matched comparison and passed across selected contexts. Omit empty summaries."
        )
        return True
    notes.append(
        "Keep native summaries. Change only when paired content-only replay helps without losing another tested history."
    )
    return False
