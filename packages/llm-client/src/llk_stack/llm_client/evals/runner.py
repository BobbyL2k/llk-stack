"""Run isolated behavioral tests using real client sessions. No raw conversations in reports."""

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from hashlib import sha256

import httpx

from ..backends.chat_completion import ChatCompletion
from ..backends.messages import Messages, MessagesResult
from ..backends.responses import Responses, ResponsesResult
from ..core import Block, Ledger, Result, Session
from ..profiles.base import ChatState
from ..profiles.messages import MessageBlocks, MessagesState
from ..profiles.probe import ProbeProfile, ReportedThinking
from ..profiles.responses import ResponseBlocks, ResponsesState
from ..tools import ToolBlocks

type EvalClient = ChatCompletion[ToolBlocks] | Responses | Messages
type EvalSession = (
    Session[ChatState[ToolBlocks], ToolBlocks]
    | Session[ResponsesState, ResponseBlocks]
    | Session[MessagesState, MessageBlocks]
)
type Answer = Result[ToolBlocks] | Result[ResponseBlocks] | Result[MessageBlocks]
type Check = Callable[[Answer], bool | None]

DEFAULT_MAX_TOKENS = 2048


class Status(StrEnum):
    SUPPORTED = "supported"
    NOT_OBSERVED = "not_observed"
    REJECTED = "rejected"
    INCONCLUSIVE = "inconclusive"
    ERROR = "error"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class Evidence:
    step: str
    control: bool
    matched: bool | None = None
    http_error: int | None = None
    finish: str | None = None
    thinking_field: str | None = None
    calls: int | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    cached_tokens: int | None = None
    reasoning_tokens: int | None = None


@dataclass(frozen=True)
class Attempt:
    status: Status
    detail: str
    evidence: tuple[Evidence, ...]


@dataclass(frozen=True)
class Finding:
    probe: str
    attempts: tuple[Attempt, ...]

    @property
    def status(self) -> Status:
        statuses = {a.status for a in self.attempts}
        return next(iter(statuses)) if len(statuses) == 1 else Status.INCONCLUSIVE


class _Stop(Exception):
    def __init__(self, status: Status, detail: str):
        self.status = status
        self.detail = detail


def thinking_field(answer: Answer) -> str | None:
    if isinstance(answer, (ResponsesResult, MessagesResult)):
        return ", ".join(answer.reasoning_fields) or None
    for block in answer.blocks:
        if isinstance(block, ReportedThinking) and block.text.strip():
            return block.field_name
    return None


def exact(expected: str) -> Check:
    return lambda answer: not answer.calls and answer.text.strip() == expected


def _count(value: object) -> int | None:
    return value if type(value) is int and value >= 0 else None


@dataclass
class Trial[F]:
    open_client: Callable[[F], EvalClient] = field(repr=False)
    key: str
    max_tokens: int
    profile: Callable[..., F]
    cache_namespace: str = ""
    evidence: list[Evidence] = field(default_factory=list)

    def marker(self, label: str = "target") -> str:
        """Stable for a matched pair of routes, distinct per probe, step and repeat."""
        return sha256(f"{self.key}/{label}".encode()).hexdigest()[:10].upper()

    async def ask(
        self,
        step: str,
        *blocks: Block | MessageBlocks | ResponseBlocks,
        check: Check,
        profile: F | None = None,
        control: bool = False,
        text_markers: tuple[str, ...] = (),
    ) -> Answer:
        async with self.open_client(profile or self.profile()) as client:
            history = Ledger(blocks).for_target(client.block_set)
            session = client.session(history)
            return await self.check(
                step, session, check, control=control, text_markers=text_markers
            )

    async def check(
        self,
        step: str,
        session: EvalSession,
        check: Check,
        *,
        control: bool = False,
        limit: int | None = None,
        text_markers: tuple[str, ...] = (),
    ) -> Answer:
        """Only a successful, complete response can establish behavior."""
        try:
            answer = await session.generate(max_output_tokens=limit or self.max_tokens)
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            self.evidence.append(Evidence(step, control, http_error=code))
            status = Status.ERROR
            if code in (400, 422):
                status = Status.INCONCLUSIVE if control else Status.REJECTED
            raise _Stop(status, f"{step} (HTTP {code})") from None
        except (
            httpx.HTTPError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
        ) as exc:
            self.evidence.append(Evidence(step, control))
            raise _Stop(Status.ERROR, f"{step} ({type(exc).__name__})") from None

        finish = answer.finish_reason
        complete = finish in ("stop", "tool_calls") or (
            limit is not None and finish == "length"
        )
        matched = check(answer) if complete else None
        self.evidence.append(
            Evidence(
                step,
                control,
                matched,
                finish=finish
                if finish in ("stop", "tool_calls", "length", "content_filter")
                else "other",
                thinking_field=thinking_field(answer),
                calls=len(answer.calls),
                prompt_tokens=_count(answer.usage.input_tokens),
                completion_tokens=_count(answer.usage.output_tokens),
                cached_tokens=_count(answer.usage.cached_tokens),
                reasoning_tokens=_count(answer.usage.reasoning_tokens),
            )
        )
        if not complete:
            raise _Stop(Status.INCONCLUSIVE, f"{step} (incomplete response)")
        if (
            not matched
            and text_markers
            and not answer.calls
            and all(marker in answer.text for marker in text_markers)
        ):
            step += " (all markers in text, no structured call)"
        if matched is None:
            raise _Stop(Status.INCONCLUSIVE, f"{step} (insufficient evidence)")
        if not matched:
            raise _Stop(Status.INCONCLUSIVE if control else Status.NOT_OBSERVED, step)
        return answer


@dataclass(frozen=True)
class Probe:
    name: str
    description: str
    run: Callable[[Trial], Awaitable[None]]
    # Paired probes keep the same hidden values while varying a task or field.
    marker_group: str | None = None
    # Each group needs one successful alternative in the same repeat.
    requires: tuple[tuple[str, ...], ...] = ()


@dataclass(frozen=True)
class Evaluator[F]:
    """Bind protocol-specific wire settings while sharing trials and scoring."""

    profile: Callable[..., F]

    async def __call__(
        self,
        open_client: Callable[[F], EvalClient],
        probes: Sequence[Probe],
        *,
        seed: int,
        repeat: int = 1,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        cache_namespace: str = "",
        progress: Callable[[Finding], None] | None = None,
    ) -> list[Finding]:
        """The first probe is the baseline. A broken baseline blocks dependent tests."""
        if repeat < 1 or max_tokens < 1 or not probes:
            raise ValueError(
                "Expected probes, a positive repeat count and a positive token budget"
            )
        findings: list[Finding] = []
        passed: list[set[str]] = [set() for _ in range(repeat)]
        for probe in probes:
            attempts = []
            for i in range(repeat):
                if findings and findings[0].attempts[i].status != Status.SUPPORTED:
                    attempts.append(Attempt(Status.SKIPPED, "baseline failed", ()))
                    continue
                missing = next(
                    (group for group in probe.requires if passed[i].isdisjoint(group)),
                    None,
                )
                if missing is not None:
                    attempts.append(
                        Attempt(Status.SKIPPED, "requires " + " or ".join(missing), ())
                    )
                    continue
                trial = Trial(
                    open_client,
                    f"{seed}/{probe.marker_group or probe.name}/{i}",
                    max_tokens,
                    self.profile,
                    cache_namespace,
                )
                try:
                    await probe.run(trial)
                    if not trial.evidence:
                        raise RuntimeError(f"Empty probe {probe.name}")
                    passed[i].add(probe.name)
                    attempt = Attempt(
                        Status.SUPPORTED, "all checks matched", tuple(trial.evidence)
                    )
                except _Stop as stop:
                    attempt = Attempt(stop.status, stop.detail, tuple(trial.evidence))
                attempts.append(attempt)
            finding = Finding(probe.name, tuple(attempts))
            findings.append(finding)
            if progress:
                progress(finding)
        return findings


# Keep the original Chat Completions entry point.
evaluate = Evaluator(ProbeProfile)


def select_probes(catalog: Sequence[Probe], names: Sequence[str]) -> tuple[Probe, ...]:
    """Catalog order is execution order. Include transitive controls once."""
    available: set[str] = set()
    for probe in catalog:
        if probe.name in available or any(
            not group or not available.issuperset(group) for group in probe.requires
        ):
            raise ValueError(
                f"Duplicate probe or invalid prerequisite order: {probe.name}"
            )
        available.add(probe.name)
    wanted = set(names) if names else available
    if unknown := wanted - available:
        raise ValueError(f"Unknown probes: {sorted(unknown)}")
    for probe in reversed(catalog):
        if probe.name in wanted:
            for group in probe.requires:
                wanted.update(group)
    return tuple(p for p in catalog if p is catalog[0] or p.name in wanted)
