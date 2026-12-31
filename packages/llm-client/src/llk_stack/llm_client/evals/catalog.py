"""Scope of a successful probe. This is independent of a particular run's verdict."""

from typing import Literal, NamedTuple

type Transport = Literal["chat_completion", "responses", "messages"]


class Assessment(NamedTuple):
    strength: Literal["Direct", "Controlled", "Indirect"]
    limit: str


# Direct observations are definitive for the sampled exchange. Controls show
# a contrast. Indirect conclusions depend on a proxy such as a cache counter.
_COMMON: dict[str, Assessment] = {
    "text": Assessment(
        "Direct",
        "One exact reply establishes the baseline. A miss blocks a profile for this route.",
    ),
    "history_user": Assessment(
        "Direct",
        "The earlier user label reached the answer. Longer histories can still be truncated.",
    ),
    "history_assistant": Assessment(
        "Direct",
        "The prior assistant label was readable. Its role may have been rewritten.",
    ),
    "initial_system": Assessment(
        "Direct",
        "The initial label was visible. Test priority separately before relying on it.",
    ),
    "initial_developer": Assessment(
        "Direct",
        "Developer text reached the answer. The route could have merged it with another role.",
    ),
    "late_system": Assessment(
        "Direct", "The late label survived. Its position and authority remain unknown."
    ),
    "late_developer": Assessment(
        "Direct",
        "The late label survived. A user-role conversion could produce the same answer.",
    ),
    "instructions": Assessment(
        "Direct",
        "The top-level label reached this response. Check later turns independently when using stored IDs.",
    ),
    "item_replay": Assessment(
        "Direct",
        "A follow-up recalled the label from full replay. Tool or opaque reasoning items need separate checks.",
    ),
    "previous_response_id": Assessment(
        "Controlled",
        "ID-only recall worked after a full replay control. Storage lifetime and consent remain application decisions.",
    ),
    "response_schema": Assessment(
        "Direct",
        "Only the schema supplied the key and value. Validate other schemas and outputs locally.",
    ),
    "output_limit": Assessment(
        "Controlled",
        "A full copy became a length stop at one reported token. Check for a minimum if counts exceed one.",
    ),
    "output_budget": Assessment(
        "Controlled",
        "The route reported exactly 24 tokens at truncation. This does not establish the maximum context.",
    ),
    "stop_sequence": Assessment(
        "Controlled",
        "The copy stopped at the delimiter. This does not identify which layer trimmed it.",
    ),
    "prefix_cache": Assessment(
        "Indirect",
        "Reported reads rose after one suffix edit. A miss can depend on cache granularity or eviction.",
    ),
    "identical_cache": Assessment(
        "Indirect",
        "An exact retry increased reported reads. A changed request may still miss.",
    ),
    "continuation_cache": Assessment(
        "Indirect",
        "The next turn recalled the label with reported reuse. Check longer or tool-bearing turns separately.",
    ),
    "stable_tool_cache": Assessment(
        "Indirect",
        "Use the unchanged fork as a control. A miss weakens conclusions about changing tools.",
    ),
    "expanded_tool_cache": Assessment(
        "Indirect",
        "Both names were visible with reported reuse. Compare the unchanged fork before blaming placement.",
    ),
    "deferred_tool_cache": Assessment(
        "Indirect",
        "Only the eager name appeared with reuse. Check hiding and invocation separately.",
    ),
    "first_tool_cache": Assessment(
        "Indirect",
        "A first late function was visible with reuse. Mixing upfront and late tools needs its own check.",
    ),
    "inline_tool_cache": Assessment(
        "Indirect",
        "Both names and the label survived with reuse. Check a structured call before using mixed definitions.",
    ),
    "search_cache": Assessment(
        "Indirect",
        "A real search led to the right call with reported reuse. Zero reads can accompany a correct call.",
    ),
    "late_system_user_cache": Assessment(
        "Indirect",
        "Both role swaps reused the prefix under controls. This suggests similar rendering, never equal authority.",
    ),
    "search_hoist_cache": Assessment(
        "Indirect",
        "Only the matching eager prime hit. A pass suggests hoisting and a risk to prefix reuse.",
    ),
    "search_schema_copies": Assessment(
        "Indirect",
        "Token growth matched two copies. Budget for duplication without assuming exact prompt text.",
    ),
    "reasoning_default": Assessment(
        "Direct",
        "A separate reasoning channel appeared. Its output name alone cannot select an input replay field.",
    ),
    "reasoning_effort": Assessment(
        "Controlled",
        "The requested effort changed visible reasoning. Internal computation and cost remain unknown.",
    ),
    "reasoning_template": Assessment(
        "Controlled",
        "The template flag changed visible reasoning. Other template flags need separate checks.",
    ),
    "thinking_control": Assessment(
        "Controlled",
        "The enabled budget and disabled setting changed visible thinking. Other budgets are untested.",
    ),
    "reasoning_summary": Assessment(
        "Controlled",
        "The output changed from content to summary. Check summary replay before relying on it.",
    ),
    "preserve_thinking": Assessment(
        "Controlled",
        "This spelling changed recall of reasoning_content on a text turn. Tool turns can differ.",
    ),
    "preserved_thinking": Assessment(
        "Controlled",
        "This alternate spelling changed text recall. Do not assume the other spelling is equivalent.",
    ),
    "tool_names": Assessment(
        "Direct",
        "Both opaque names were readable. A miss may be a formatting error. Check structured calls too.",
    ),
    "tool_order": Assessment(
        "Controlled",
        "The reported order followed both permutations. This cannot locate definitions in the prompt.",
    ),
    "tool_description": Assessment(
        "Direct",
        "Only the description contained the label. A callable name alone would not establish this.",
    ),
    "tool_call": Assessment(
        "Direct",
        "The route emitted one structured no-argument call. Check arguments and results before binding handlers.",
    ),
    "tool_schema_visibility": Assessment(
        "Direct",
        "The model copied the key and enum without a call. Compare tool_schema to isolate encoding problems.",
    ),
    "tool_schema": Assessment(
        "Direct",
        "The structured call matched this schema. A grammar may have supplied the arguments. Validate locally.",
    ),
    "tool_schema_no_think": Assessment(
        "Direct",
        "The call matched without a reasoning field. Compare tool_schema before attributing a difference to effort.",
    ),
    "tool_schema_none": Assessment(
        "Direct",
        "The call matched under effort none. A missing reasoning field cannot prove computation stopped.",
    ),
    "tool_result": Assessment(
        "Direct",
        "A generated call continued with the exact result. Multiple pending IDs need a separate check.",
    ),
    "assistant_call": Assessment(
        "Direct",
        "Both labels survived replay together. This does not test generation of interleaved output.",
    ),
    "parallel_calls": Assessment(
        "Direct",
        "Two distinct calls arrived in one reply. This says nothing about safe concurrent execution.",
    ),
    "reversed_results": Assessment(
        "Controlled",
        "The answers followed IDs across both result orders. Keep IDs and validate pending calls.",
    ),
    "tool_choice_named": Assessment(
        "Controlled",
        "The backup displaced the preferred tool. Check returned names even when forcing a choice.",
    ),
    "tool_choice_none": Assessment(
        "Controlled",
        "The call disappeared and the fallback matched. Inspect call counts if only the fallback text failed.",
    ),
    "tool_choice_required": Assessment(
        "Controlled",
        "A required call displaced a text answer. Validate arguments independently.",
    ),
    "parallel_tool_calls": Assessment(
        "Controlled",
        "The setting reduced two calls to one. Still enforce any application limit locally.",
    ),
    "deferred_tool": Assessment(
        "Indirect",
        "One name disappeared from the inventory. Omission alone cannot prove the schema was hidden.",
    ),
    "inline_tool": Assessment(
        "Controlled",
        "The late system declaration produced the expected call. The server may have moved it upfront.",
    ),
    "additional_tools": Assessment(
        "Controlled",
        "The first late definition worked alone. Test additional_tools_mixed before combining placements.",
    ),
    "additional_tools_mixed": Assessment(
        "Controlled",
        "The late tool worked beside an eager one. The test does not invoke the eager tool too.",
    ),
    "additional_tool_result": Assessment(
        "Direct",
        "A new function completed a real round trip. It was the first function declared.",
    ),
    "search_visibility": Assessment(
        "Controlled",
        "The structured search exposed a name after empty and plain controls. A call still needs testing.",
    ),
    "search_call": Assessment(
        "Controlled",
        "A synthetic search result enabled the exact call. This skips generation of the search itself.",
    ),
    "search_initiate": Assessment(
        "Controlled",
        "A native search call was emitted. Confirm result handling with search_result.",
    ),
    "search_result": Assessment(
        "Direct",
        "Search, invocation and final result completed. This does not establish when the schema entered the prompt.",
    ),
    "reference_visibility": Assessment(
        "Controlled",
        "Only the reference revealed the token after hiding. Inspect the name-only control for early exposure.",
    ),
    "reference_selection": Assessment(
        "Controlled",
        "The model returned only the selected labels for three subsets. This is no access-control guarantee.",
    ),
    "reference_result": Assessment(
        "Direct",
        "A predeclared reference completed a real lookup. Late declaration follows a different path.",
    ),
    "reference_late_result": Assessment(
        "Direct",
        "Search, late reference, call and result worked without cache requirements. Test predeclared hiding separately.",
    ),
    "reference_cache": Assessment(
        "Indirect",
        "A hidden name, correct call and reported reuse coincided. Check description visibility separately.",
    ),
    "reference_late_cache": Assessment(
        "Indirect",
        "A newly declared tool was called with reported reuse. Inspect the next turn before choosing late loading.",
    ),
    "reference_continuation_cache": Assessment(
        "Indirect",
        "The final answer reused the expanded input with thinking disabled. Loading itself may still miss.",
    ),
    "reference_prefix_cache": Assessment(
        "Indirect",
        "Only the absent-definition prime hit. This suggests the initial prefix omitted the function.",
    ),
    "reference_cost": Assessment(
        "Indirect",
        "Input growth fit zero copies before loading and one after. This measures token cost, not secrecy.",
    ),
    "dispatch_cache": Assessment(
        "Indirect",
        "The fixed dispatcher got nested arguments with reported reuse. Native deferred calls may still fail.",
    ),
    "client_visibility": Assessment(
        "Controlled",
        "The expanded description revealed its token. Check client_call for restrictions on callable names.",
    ),
    "client_call": Assessment(
        "Controlled",
        "A result-only definition led to the exact call. Check client_types before passing typed arguments.",
    ),
    "client_result": Assessment(
        "Direct",
        "A live search, late lookup and final answer worked. Check types before binding a handler.",
    ),
    "client_types": Assessment(
        "Controlled",
        "The call preserved integer, boolean and numeric string types. Validate other shapes separately.",
    ),
    "client_visibility_cache": Assessment(
        "Indirect",
        "The token was readable with reported reuse. A hit does not make the tool callable.",
    ),
    "client_cache": Assessment(
        "Indirect",
        "A live search led to the right call with reported reuse. No correct call means no cache verdict.",
    ),
}

for _context, _scope in (
    ("text", "a plain text turn"),
    ("declared", "a turn with an unused tool"),
    ("tool", "a call with its result"),
):
    for _field, _source in (
        ("reasoning", "reasoning"),
        ("reasoning_content", "reasoning_content"),
        ("content", "content with an empty summary"),
        ("content_only", "content without summary"),
        ("summary", "a summary"),
        ("thinking", "unsigned thinking"),
    ):
        _COMMON[f"replay_{_context}_{_field}"] = Assessment(
            "Controlled",
            f"Recall from {_source} passed both controls for {_scope}. Other histories need separate tests.",
        )


def assessment(transport: Transport, name: str) -> Assessment:
    if transport == "messages":
        if name == "stop_sequence":
            return Assessment(
                "Controlled",
                "The text, stop reason and reported delimiter matched. Other delimiters are untested.",
            )
        if name == "late_system":
            return Assessment(
                "Direct",
                "A system label following a user turn was readable. This does not test arbitrary placement or priority.",
            )
        if name == "tool_schema_no_think":
            return Assessment(
                "Direct",
                "A typed call succeeded with thinking disabled. Compare thinking_control to check the switch itself.",
            )
    return _COMMON[name]
