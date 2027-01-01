"""Inspect Chat Completions, Responses or Messages via LLM client sessions."""

import argparse
import asyncio
import json
import math
import os
import secrets
from collections import Counter
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from _connection import connection, messages_base_url

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.backends.messages import Messages
from llk_stack.llm_client.backends.responses import Responses
from llk_stack.llm_client.evals import chat_completion, messages, responses
from llk_stack.llm_client.evals.catalog import assessment
from llk_stack.llm_client.evals.recommend import (
    profile_example,
    recommend,
    tuning_probes,
)
from llk_stack.llm_client.evals.runner import (
    DEFAULT_MAX_TOKENS,
    Finding,
    Status,
    evaluate,
)
from llk_stack.llm_client.profiles.probe import ProbeProfile
from llk_stack.llm_client.profiles.probe_messages import MessagesProbeProfile
from llk_stack.llm_client.profiles.probe_responses import ResponsesProbeProfile

CATALOGS = {
    "chat_completion": chat_completion,
    "responses": responses,
    "messages": messages,
}


def progress(finding: Finding) -> None:
    failed = [a.detail for a in finding.attempts if a.status != Status.SUPPORTED]
    fields = {
        e.thinking_field
        for a in finding.attempts
        for e in a.evidence
        if e.thinking_field
    }
    detail = ", ".join(dict.fromkeys(failed)) or ", ".join(sorted(fields))
    if finding.status == Status.SUPPORTED:
        if finding.probe == "search_hoist_cache":
            detail = "only the matching upfront definition reused the search prefix"
        elif finding.probe == "search_schema_copies":
            detail = "search matched the two-copy control"
        elif finding.probe == "reference_prefix_cache":
            detail = "only the prefix without the lookup matched the reference"
        elif finding.probe == "reference_cost":
            detail = "description growth matched one copy on load and zero before"
        elif finding.probe == "late_system_user_cache":
            detail = "late system and user turns reused each other's prefix"
    passed = len(finding.attempts) - len(failed)
    print(
        f"{finding.probe:32} {finding.status:15} {passed}/{len(finding.attempts)}  {detail}",
        flush=True,
    )


def differences(routes: dict) -> dict[str, dict[str, str]] | None:
    """Only compare routes whose baseline passed in every trial."""
    if any(t["findings"][0]["status"] != Status.SUPPORTED for t in routes.values()):
        return None
    changed = {}
    for row in zip(*(t["findings"] for t in routes.values()), strict=True):
        statuses = {name: f["status"] for name, f in zip(routes, row, strict=True)}
        if len(set(statuses.values())) > 1:
            changed[row[0]["probe"]] = statuses
    return changed


def _tokens(step: dict) -> str:
    if step.get("prompt_tokens") is None:
        return "—"
    cached = step.get("cached_tokens")
    return f"{cached if cached is not None else '—'}/{step['prompt_tokens']}"


def placement_table(routes: dict) -> list[str]:
    """Include all controls. A single warm count cannot establish placement."""
    lines = []
    for row in zip(*(r["findings"] for r in routes.values()), strict=True):
        name = row[0]["probe"]
        if name == "late_system_user_cache":
            labels = ("stable", "changed", "user-system", "system-user")
            title = "Late role comparison"
            description = (
                "Cached/input tokens for each prime → follow-up. The last two cases "
                "change only the late role, in opposite directions."
            )
        elif name in ("search_hoist_cache", "reference_prefix_cache"):
            labels = ("stable", "changed", "absent", "decoy", "match")
            title = "Search prefix comparison"
            description = (
                "Cached/input tokens for each prime → follow-up. Stable and changed calibrate reuse. "
                "The search trials prime without the function, with an altered description, then with an exact match."
            )
        elif name == "search_schema_copies":
            labels = ("upfront", "result", "both", "search")
            title = "Search description cost"
            description = (
                "Cached/input tokens for short → padded descriptions, with the change in input tokens in parentheses. "
                "Compare native search with the explicit one-copy and two-copy controls."
            )
        elif name == "reference_cost":
            labels = ("eager", "hidden", "loaded")
            title = "Deferred description cost"
            description = (
                "Cached/input tokens for short → padded descriptions, with the change in input tokens in parentheses. "
                "Compare an eager definition, a deferred definition with a plain name and a tool reference."
            )
        else:
            continue
        lines.extend(
            [
                "",
                f"## {title}",
                "",
                description,
                "",
                "| Trial | Case | " + " | ".join(routes) + " |",
                "| --- " * (len(routes) + 2) + "|",
            ]
        )
        for index, attempts in enumerate(
            zip(*(f["attempts"] for f in row), strict=True), 1
        ):
            by_step = [{e["step"]: e for e in a["evidence"]} for a in attempts]
            for label in labels:
                cells = [str(index), label]
                for steps in by_step:
                    if name.endswith("_cache"):
                        a, b = (
                            steps.get(f"prime {label}", {}),
                            steps.get(f"reuse {label}", {}),
                        )
                    else:
                        a, b = (
                            steps.get(f"{label} short", {}),
                            steps.get(f"{label} padded", {}),
                        )
                    cell = f"{_tokens(a)} → {_tokens(b)}"
                    if (
                        name in ("search_schema_copies", "reference_cost")
                        and a.get("prompt_tokens")
                        and b.get("prompt_tokens")
                    ):
                        cell += f" ({b['prompt_tokens'] - a['prompt_tokens']:+})"
                    cells.append(cell)
                lines.append("| " + " | ".join(cells) + " |")
    return lines


def token_table(routes: dict) -> list[str]:
    """Keep measurements alongside verdicts when comparing budgets and cache reuse."""
    rows = []
    for row in zip(*(route["findings"] for route in routes.values()), strict=True):
        name = row[0]["probe"]
        if name in (
            "search_hoist_cache",
            "reference_prefix_cache",
            "late_system_user_cache",
        ):
            continue
        if name not in {"output_limit", "output_budget"} and not name.endswith(
            "_cache"
        ):
            continue
        for index, attempts in enumerate(
            zip(*(f["attempts"] for f in row), strict=True), 1
        ):
            cells = [f"`{name}`", str(index)]
            for attempt in attempts:
                steps = attempt["evidence"]
                if (
                    len(steps) < 2
                    or steps[-1]["control"]
                    or (name == "reference_cache" and len(steps) < 4)
                ):
                    cells.append("—")
                elif name.endswith("_cache"):
                    cells.append(" → ".join(_tokens(x) for x in steps[-2:]))
                else:
                    count = steps[-1]["completion_tokens"]
                    cells.append(str(count) if count is not None else "—")
            rows.append("| " + " | ".join(cells) + " |")
    if not rows:
        return []
    return [
        "",
        "## Reported tokens",
        "",
        "Output rows show completion tokens for requests capped at 1 (`output_limit`) or 24 (`output_budget`).",
        "Cache rows show cached/prompt tokens for the initial long prompt and its follow-up. A dash means a measurement is unavailable.",
        "",
        "| Probe | Trial | " + " | ".join(routes) + " |",
        "| --- " * (len(routes) + 2) + "|",
        *rows,
    ]


def failure_note(attempt: dict) -> str:
    note = f"`{attempt['status']}` · {attempt['detail']}"
    if attempt["evidence"]:
        last = attempt["evidence"][-1]
        if last["control"]:
            note += " (control)"
        if last["finish"]:
            note += f" · finish `{last['finish']}`, calls {last['calls']}"
    return note


def write_matrix(path: Path, report: dict) -> None:
    docs = Path(__file__).resolve().parents[1] / "docs" / "evals"
    links = quote(os.path.relpath(docs, path.parent))
    transport = report["transport"]
    title = {
        "chat_completion": "Chat Completions",
        "responses": "Responses",
        "messages": "Messages",
    }[transport]

    def probe_link(name: str) -> str:
        subdir = f"{transport}/" if (docs / transport / f"{name}.md").is_file() else ""
        return f"[`{name}`]({links}/{subdir}{name}.md)"

    routes = report["targets"]
    temperature = (
        report["temperature"] if report["temperature"] is not None else "server default"
    )
    lines = [
        f"# {title} capability comparison",
        "",
        (
            f"Started {report['started_at']} · Seed {report['seed']} · "
            f"{report['repeat']} trial(s) · Temperature {temperature} · "
            f"Default output limit {report['max_tokens']} tokens"
        ),
        "",
        f"[Verdict rules]({links}/README.md#reading-the-results) · Counts show successful trials.",
        "",
    ]
    for route, target in routes.items():
        model = target["model"].replace("`", "").replace("\n", " ")
        fields = sorted(
            {
                step["thinking_field"]
                for finding in target["findings"]
                for attempt in finding["attempts"]
                for step in attempt["evidence"]
                if step["thinking_field"]
            }
        )
        suffix = (
            " · Reasoning in " + ", ".join(f"`{f}`" for f in fields) if fields else ""
        )
        lines.append(f"- `{route}` requested `{model}`{suffix}")
    totals = {
        name: Counter(f["status"] for f in target["findings"])
        for name, target in routes.items()
    }
    statuses = [s for s in Status if any(counts[s] for counts in totals.values())]
    lines.extend(
        [
            "",
            "| Route | " + " | ".join(statuses) + " |",
            "| --- " * (len(statuses) + 1) + "|",
        ]
    )
    for name, counts in totals.items():
        cells = " | ".join(str(counts[s]) for s in statuses)
        lines.append(f"| `{name}` | {cells} |")

    if len(routes) > 1:
        changed = differences(routes)
        if changed is None:
            lines.extend(
                ["", "Comparison unavailable because a route failed the baseline."]
            )
        elif changed:
            names = ", ".join(probe_link(name) for name in changed)
            lines.extend(["", f"**Different verdicts** · {names}"])
        else:
            lines.extend(["", "All routes returned the same verdicts."])
    suggestions = {name: t for name, t in routes.items() if "profile" in t}
    if suggestions:
        guide = quote(os.path.relpath(docs.parent / "PROFILES.md", path.parent))
        lines.extend(
            [
                "",
                "## Suggested profiles",
                "",
                f"Review the [selection rules]({guide}) before applying settings.",
            ]
        )
    for route, target in suggestions.items():
        lines.extend(["", f"### `{route}`", ""])
        if target["profile"] is not None:
            lines.extend(
                ["```python", profile_example(transport, target["profile"]), "```", ""]
            )
        lines.extend(f"- {note}" for note in target["profile_notes"])
    catalog = links if transport == "chat_completion" else f"{links}/{transport}"
    lines.extend(
        [
            "",
            "## Probe results",
            "",
            f"[Evidence strength]({catalog}/README.md#probe-catalog) describes what a pass would establish.",
            "",
            "| Probe | Strength | " + " | ".join(routes) + " | Scope if supported |",
            "| --- " * (len(routes) + 3) + "|",
        ]
    )
    notes = []
    for row in zip(*(target["findings"] for target in routes.values()), strict=True):
        name = row[0]["probe"]
        scope = assessment(transport, name)
        cells = [probe_link(name), scope.strength]
        for route, finding in zip(routes, row, strict=True):
            attempts = finding["attempts"]
            failed = [
                failure_note(a) for a in attempts if a["status"] != Status.SUPPORTED
            ]
            cells.append(
                f"{finding['status']} ({len(attempts) - len(failed)}/{len(attempts)})"
            )
            if failed:
                notes.append(
                    f"- `{route}` · `{name}` · " + ", ".join(dict.fromkeys(failed))
                )
        cells.append(
            scope.limit if any(f["status"] == Status.SUPPORTED for f in row) else "—"
        )
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(token_table(routes))
    lines.extend(placement_table(routes))
    if notes:
        lines.extend(["", "## Checks that did not pass", "", *notes])
    path.write_text("\n".join(lines) + "\n")


async def run(args: argparse.Namespace) -> int:
    targets = {name: connection(name) for name in args.connection}
    if args.model:
        for settings in targets.values():
            settings["MODEL_ID"] = args.model
    probes = CATALOGS[args.transport].select(args.only)
    evaluator = {
        "chat_completion": evaluate,
        "responses": responses.evaluate,
        "messages": messages.evaluate,
    }[args.transport]
    report = {
        "version": 1,
        "transport": args.transport,
        "started_at": datetime.now(UTC).isoformat(),
        "seed": args.seed,
        "repeat": args.repeat,
        "max_tokens": args.max_tokens,
        "temperature": args.temperature,
        "targets": {},
    }
    print(f"{len(probes)} probes, {args.repeat} trial(s), seed {args.seed}")
    failed = False
    for name, settings in targets.items():
        print(f"\n{name} ({settings['MODEL_ID']})", flush=True)

        def open_client(
            profile: ProbeProfile | ResponsesProbeProfile | MessagesProbeProfile,
            settings=settings,
            bifrost=name in args.bifrost,
        ):
            if args.temperature is not None:
                profile = replace(
                    profile,
                    request_options={
                        "temperature": args.temperature,
                        **profile.request_options,
                    },
                )
            if isinstance(profile, MessagesProbeProfile):
                return Messages(
                    base_url=messages_base_url(settings["BASE_URL"], bifrost=bifrost),
                    model=settings["MODEL_ID"],
                    api_key=settings["API_KEY"],
                    profile=profile,
                    timeout=args.timeout,
                )
            if isinstance(profile, ResponsesProbeProfile):
                return Responses(
                    base_url=settings["BASE_URL"],
                    model=settings["MODEL_ID"],
                    api_key=settings["API_KEY"],
                    profile=profile,
                    timeout=args.timeout,
                )
            return ChatCompletion(
                base_url=settings["BASE_URL"],
                model=settings["MODEL_ID"],
                api_key=settings["API_KEY"],
                profile=profile,
                timeout=args.timeout,
            )

        results = await evaluator(
            open_client,
            probes,
            seed=args.seed,
            repeat=args.repeat,
            max_tokens=args.max_tokens,
            cache_namespace=name
            if args.transport == "chat_completion"
            else f"{args.transport}/{name}",
            progress=progress,
        )
        counts = Counter(r.status for r in results)
        print("  ".join(f"{n} {status}" for status, n in counts.items()))
        suggestion = recommend(args.transport, results)
        print(f"\nSuggested profile for {name}")
        if suggestion.settings is not None:
            print(profile_example(args.transport, suggestion.settings))
        for note in suggestion.notes:
            print(f"- {note}")
        report["targets"][name] = {
            "model": settings["MODEL_ID"],
            "profile": suggestion.settings,
            "profile_notes": suggestion.notes,
            "findings": [
                {
                    **asdict(r),
                    "status": r.status,
                    **assessment(args.transport, r.probe)._asdict(),
                }
                for r in results
            ],
        }
        failed |= results[0].status != Status.SUPPORTED or any(
            a.status == Status.ERROR for r in results for a in r.attempts
        )
    if len(targets) > 1:
        changed = differences(report["targets"])
        if changed is None:
            print("\nComparison unavailable because a route failed the baseline.")
        else:
            print(f"\n{len(changed)} differing verdicts across routes")
            for probe, statuses in changed.items():
                print(
                    f"{probe:32}",
                    "  ".join(f"{name}={status}" for name, status in statuses.items()),
                )
    if args.json:
        args.json.write_text(json.dumps(report, indent=2) + "\n")
    if args.markdown:
        write_matrix(args.markdown, report)
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--transport",
        choices=tuple(CATALOGS),
        default="chat_completion",
        help="Select the HTTP endpoint and matching probe catalog (default %(default)s).",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List probes and evidence strength without credentials or requests.",
    )
    parser.add_argument(
        "--connection",
        nargs="+",
        default=[os.getenv("LLM_CONNECTION", "default")],
        help="One or more connection names. Defaults to LLM_CONNECTION or default.",
    )
    parser.add_argument(
        "--model",
        help="Override the model ID for this run on every selected connection.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=120,
        help="HTTP timeout in seconds. Increase it for cold model loads (default %(default)s).",
    )
    parser.add_argument(
        "--bifrost",
        nargs="+",
        default=[],
        metavar="CONNECTION",
        help="Messages connections that use Bifrost's /anthropic integration.",
    )
    subset = parser.add_mutually_exclusive_group()
    subset.add_argument(
        "--tune",
        action="store_true",
        help="Run focused profile checks without cache or storage tests. Defaults to two trials.",
    )
    subset.add_argument(
        "--only",
        nargs="+",
        default=[],
        metavar="PROBE",
        help="Select probes by name. Includes the text baseline and prerequisites.",
    )
    parser.add_argument(
        "--repeat",
        type=int,
        help="Trials per probe with fresh markers. Default 1, or 2 with --tune.",
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=DEFAULT_MAX_TOKENS,
        help="Output token limit per generation (default %(default)s).",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        help="Optional sampling temperature. Otherwise use the server default.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=secrets.randbits(48),
        help="Reuse markers from a previous run.",
    )
    parser.add_argument(
        "--json",
        type=Path,
        metavar="FILE",
        help="Save findings and suggested production profile arguments by route.",
    )
    parser.add_argument(
        "--markdown",
        type=Path,
        metavar="FILE",
        help="Save the comparison table and copyable Python profiles.",
    )
    args = parser.parse_args()
    if args.repeat is None:
        args.repeat = 2 if args.tune else 1
    if args.tune:
        args.only = tuning_probes(args.transport)
    catalog = CATALOGS[args.transport]
    if args.bifrost and (
        args.transport != "messages" or set(args.bifrost).difference(args.connection)
    ):
        parser.error("--bifrost requires selected Messages connection names")
    try:
        probes = catalog.select(args.only)
    except ValueError as exc:
        parser.error(str(exc))
    if args.list:
        for p in probes:
            scope = assessment(args.transport, p.name)
            requirements = " and ".join(" or ".join(group) for group in p.requires)
            suffix = f" (requires {requirements})" if requirements else ""
            print(
                f"{p.name:32} {scope.strength:10} {p.description}{suffix} — {scope.limit}"
            )
        return
    if args.repeat < 1 or args.max_tokens < 1:
        parser.error("Repeat count and token budget must be positive")
    if args.model is not None and not args.model.strip():
        parser.error("Expected a model ID")
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("Timeout must be finite and positive")
    if args.temperature is not None and (
        not math.isfinite(args.temperature) or args.temperature < 0
    ):
        parser.error("Sampling temperature must be finite and nonnegative")
    for path, extension in ((args.json, ".json"), (args.markdown, ".md")):
        if path and (path.suffix != extension or path.is_dir()):
            parser.error(f"Use a {extension} report file")
        if path and not path.parent.is_dir():
            parser.error("Choose an existing directory for the report")
    try:
        raise SystemExit(asyncio.run(run(args)))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
