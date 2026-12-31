"""Inspect Chat Completions via LLM client sessions. Run with uv run examples/probe.py."""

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

from _connection import connection

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.evals.chat_completion import PROBES, select
from llk_stack.llm_client.evals.runner import (
    DEFAULT_MAX_TOKENS,
    Finding,
    Status,
    evaluate,
)
from llk_stack.llm_client.profiles.probe import ProbeProfile


def progress(finding: Finding) -> None:
    if finding.status == Status.SKIPPED:
        return
    failed = [a.detail for a in finding.attempts if a.status != Status.SUPPORTED]
    fields = {
        e.thinking_field
        for a in finding.attempts
        for e in a.evidence
        if e.thinking_field
    }
    detail = ", ".join(dict.fromkeys(failed)) or ", ".join(sorted(fields))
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


def token_table(routes: dict) -> list[str]:
    """Keep measurements alongside verdicts when comparing budgets and cache reuse."""
    rows = []
    for row in zip(*(route["findings"] for route in routes.values()), strict=True):
        name = row[0]["probe"]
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
                if len(steps) < 2 or steps[-1]["control"]:
                    cells.append("—")
                elif name.endswith("_cache"):
                    cells.append(
                        " → ".join(
                            f"{x['cached_tokens']}/{x['prompt_tokens']}"
                            if x["cached_tokens"] is not None
                            and x["prompt_tokens"] is not None
                            else "—"
                            for x in steps[-2:]
                        )
                    )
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
    routes = report["targets"]
    temperature = (
        report["temperature"] if report["temperature"] is not None else "server default"
    )
    lines = [
        "# Chat Completions capability comparison",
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
            names = ", ".join(f"[`{name}`]({links}/{name}.md)" for name in changed)
            lines.extend(["", f"**Different verdicts** · {names}"])
        else:
            lines.extend(["", "All routes returned the same verdicts."])
    lines.extend(
        [
            "",
            "## Probe results",
            "",
            "| Probe | " + " | ".join(routes) + " |",
            "| --- " * (len(routes) + 1) + "|",
        ]
    )
    notes = []
    for row in zip(*(target["findings"] for target in routes.values()), strict=True):
        name = row[0]["probe"]
        cells = [f"[`{name}`]({links}/{name}.md)"]
        for route, finding in zip(routes, row, strict=True):
            attempts = finding["attempts"]
            failed = [
                failure_note(a) for a in attempts if a["status"] != Status.SUPPORTED
            ]
            cells.append(
                f"{finding['status']} ({len(attempts) - len(failed)}/{len(attempts)})"
            )
            if failed and finding["status"] != Status.SKIPPED:
                notes.append(
                    f"- `{route}` · `{name}` · " + ", ".join(dict.fromkeys(failed))
                )
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(token_table(routes))
    if notes:
        lines.extend(["", "## Checks that did not pass", "", *notes])
    path.write_text("\n".join(lines) + "\n")


async def run(args: argparse.Namespace) -> int:
    targets = {name: connection(name) for name in args.env}
    probes = select(args.only)
    report = {
        "version": 1,
        "transport": "chat_completion",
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

        def open_client(profile: ProbeProfile, settings=settings):
            if args.temperature is not None:
                profile = replace(
                    profile,
                    request_options={
                        "temperature": args.temperature,
                        **profile.request_options,
                    },
                )
            return ChatCompletion(
                base_url=settings["BASE_URL"],
                model=settings["MODEL_ID"],
                api_key=settings["API_KEY"],
                profile=profile,
            )

        results = await evaluate(
            open_client,
            probes,
            seed=args.seed,
            repeat=args.repeat,
            max_tokens=args.max_tokens,
            cache_namespace=name,
            progress=progress,
        )
        counts = Counter(r.status for r in results)
        print("  ".join(f"{n} {status}" for status, n in counts.items()))
        report["targets"][name] = {
            "model": settings["MODEL_ID"],
            "findings": [{**asdict(r), "status": r.status} for r in results],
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
        "--list",
        action="store_true",
        help="List probes without reading credentials or making requests.",
    )
    parser.add_argument(
        "--env",
        nargs="+",
        default=[os.getenv("LLM_ENV", "default")],
        help="One or more connection names.",
    )
    parser.add_argument(
        "--only",
        nargs="+",
        choices=[p.name for p in PROBES],
        default=[],
        metavar="PROBE",
        help="Select probes by name. The text baseline always runs.",
    )
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="Trials per probe, each with fresh markers.",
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
        "--json", type=Path, metavar="FILE", help="Save a sanitized JSON report."
    )
    parser.add_argument(
        "--markdown",
        type=Path,
        metavar="FILE",
        help="Save a Markdown matrix linked to the probe documents.",
    )
    args = parser.parse_args()
    if args.list:
        for p in PROBES:
            print(f"{p.name:32} {p.description}")
        return
    if args.repeat < 1 or args.max_tokens < 1:
        parser.error("Repeat count and token budget must be positive")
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
