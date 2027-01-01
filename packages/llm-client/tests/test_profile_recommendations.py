"""Keep the catalogs, recommendations and actual production requests in sync."""

import asyncio
import importlib
import json
import runpy
import sys
from dataclasses import asdict, replace
from pathlib import Path

import httpx
import pytest

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.backends.messages import Messages
from llk_stack.llm_client.backends.responses import Responses
from llk_stack.llm_client.core import Instruction, Text, Thinking
from llk_stack.llm_client.evals import chat_completion, messages, responses
from llk_stack.llm_client.evals.catalog import assessment
from llk_stack.llm_client.evals.recommend import (
    profile_example,
    recommend,
    tuning_probes,
)
from llk_stack.llm_client.evals.runner import Attempt, Evaluator, Finding, Status
from llk_stack.llm_client.evals.tools import late_result
from llk_stack.llm_client.profiles.chat_completion import ChatCompletionProfile
from llk_stack.llm_client.profiles.messages import MessagesProfile
from llk_stack.llm_client.profiles.responses import ResponsesProfile
from llk_stack.llm_client.tools import ToolCall, ToolDefinition, ToolResult

from .test_evals import reference, reply
from .test_message_evals import Endpoint
from .test_response_evals import NativeEndpoint

PACKAGE = Path(__file__).resolve().parents[1]
PROFILES = {
    "chat_completion": ChatCompletionProfile,
    "responses": ResponsesProfile,
    "messages": MessagesProfile,
}


@pytest.mark.parametrize("catalog", [chat_completion, responses, messages])
def test_each_probe_has_the_published_strength_and_scope(catalog):
    transport = catalog.__name__.split(".")[-1]
    path = PACKAGE / "docs/evals"
    if transport != "chat_completion":
        path /= transport
    table = (path / "README.md").read_text().split("## Probe catalog")[1]
    rows = [line for line in table.splitlines() if line.startswith("| [`")]
    assert len(rows) == len(catalog.PROBES)
    for probe in catalog.PROBES:
        scope = assessment(transport, probe.name)
        assert scope.strength in {"Direct", "Controlled", "Indirect"}
        if probe.name in tuning_probes(transport):
            assert scope.strength != "Indirect"
        assert scope.limit
        (row,) = [r for r in rows if r.startswith(f"| [`{probe.name}`](")]
        assert row.endswith(
            f" | {probe.description} | {scope.strength} | {scope.limit} |"
        )


def finding(name, *statuses):
    return Finding(
        name,
        tuple(
            Attempt(status, "synthetic", ())
            for status in (statuses or (Status.SUPPORTED,) * 2)
        ),
    )


def suggest(transport, *probes):
    return recommend(
        transport,
        [finding("text"), *(finding(p) if isinstance(p, str) else p for p in probes)],
    )


@pytest.mark.parametrize("transport", PROFILES)
def test_baseline_and_repeat_guards(transport):
    assert recommend(transport, []).settings is None
    for status in Status:
        if status != Status.SUPPORTED:
            assert (
                recommend(
                    transport, [finding("text", status, Status.SUPPORTED)]
                ).settings
                is None
            )
    with pytest.raises(ValueError):
        suggest(transport, "text")
    one = [
        finding(p, Status.SUPPORTED)
        for p in (
            "text",
            "reference_late_result",
            "replay_text_reasoning",
            "previous_response_id",
        )
    ]
    suggestion = recommend(transport, one)
    assert suggestion.settings is not None and "--repeat" in suggestion.notes[0]
    defaults = asdict(PROFILES[transport]())
    assert defaults | suggestion.settings == defaults


def test_choose_one_verified_chat_field_and_preserve_explicit_policy():
    r = suggest(
        "chat_completion",
        "replay_text_reasoning",
        "replay_text_reasoning_content",
        "replay_tool_reasoning",
        "late_system",
        "initial_developer",
    )
    assert r.settings is not None
    assert r.settings["reasoning_field"] == "reasoning"
    assert r.settings["instruction_policy"] == "strict"
    conflict = suggest(
        "chat_completion", "replay_text_reasoning", "replay_declared_reasoning_content"
    )
    assert (
        conflict.settings is not None and conflict.settings["reasoning_field"] is None
    )
    output_only = suggest("chat_completion", "reasoning_default", "reasoning_effort")
    assert (
        output_only.settings is not None
        and output_only.settings["reasoning_field"] is None
    )
    toggle = suggest("chat_completion", "preserved_thinking")
    assert toggle.settings is not None
    assert ChatCompletionProfile(**toggle.settings).options() == {
        "chat_template_kwargs": {"preserved_thinking": True}
    }


@pytest.mark.parametrize("miss", [Status.NOT_OBSERVED, Status.REJECTED])
def test_responses_only_adjusts_matched_replay_and_never_opts_into_storage(miss):
    probes = [
        finding("replay_text_content", miss, miss),
        "replay_text_content_only",
        "previous_response_id",
    ]
    r = suggest("responses", *probes)
    assert r.settings is not None
    assert r.settings["omit_empty_reasoning_summary"]
    assert not r.settings["use_previous_response_id"]
    r = suggest("responses", *probes, "replay_tool_content")
    assert r.settings is not None and not r.settings["omit_empty_reasoning_summary"]
    for status in (Status.ERROR, Status.SKIPPED, Status.INCONCLUSIVE, Status.SUPPORTED):
        r = suggest(
            "responses",
            finding("replay_text_content", status, status),
            "replay_text_content_only",
        )
        assert r.settings is not None and not r.settings["omit_empty_reasoning_summary"]


@pytest.mark.parametrize("transport", ["chat_completion", "responses"])
def test_cache_hits_and_partial_evidence_cannot_enable_discovery(transport):
    checks = ("client_call", "client_result", "client_visibility", "client_types")
    for omitted in checks:
        rest = [name for name in checks if name != omitted]
        for status in Status:
            if status == Status.SUPPORTED:
                continue
            r = suggest(
                transport,
                *rest,
                "client_cache",
                "client_visibility_cache",
                finding(omitted, Status.SUPPORTED, status),
            )
            assert (
                r.settings is not None and r.settings["tool_loading_policy"] != "client"
            )
            assert omitted in " ".join(r.notes)
    r = suggest(
        transport,
        *checks,
        finding("client_cache", Status.NOT_OBSERVED, Status.NOT_OBSERVED),
    )
    assert r.settings is not None and r.settings["tool_loading_policy"] == "client"
    assert not PROFILES[transport](**r.settings).deferred_tools


def test_messages_requires_the_late_round_trip_even_with_cache_hits():
    r = suggest(
        "messages", "reference_late_cache", "reference_result", "reference_visibility"
    )
    assert r.settings == {"late_tools": "reject"}
    r = suggest(
        "messages",
        "reference_late_result",
        finding("reference_visibility", Status.NOT_OBSERVED, Status.NOT_OBSERVED),
    )
    assert r.settings == {"late_tools": "defer"}
    assert "hiding" in " ".join(r.notes)


@pytest.mark.parametrize("field", ["reasoning", "reasoning_content", None])
def test_generated_chat_profile_is_strict_and_preserves_ledger(field):
    probes = [f"replay_text_{field}"] if field else ["reasoning_default"]
    settings = suggest("chat_completion", *probes).settings
    assert settings is not None
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        return reply("ok", reasoning_content="retained")

    async def run():
        async with ChatCompletion(
            base_url="https://test.invalid",
            api_key="test",
            model="alias",
            profile=ChatCompletionProfile(**settings),
            transport=httpx.MockTransport(handler),
        ) as api:
            session = api.session()
            session.append(ToolDefinition("stock", "stock", {}), Text("user", "ask"))
            await session.generate()
            assert session.blocks[-2] == Thinking("retained")
            session.append(Text("user", "check"))
            await session.generate()
            expected = {"role": "assistant", "content": "ok"}
            if field:
                expected[field] = "retained"
            assert sent[1]["messages"][1] == expected
            assert "chat_template_kwargs" not in sent[1]
            snapshot = session.export()
            for block in (
                Instruction("developer", "rule"),
                ToolResult("missing", "bad"),
                ToolCall("id", "unknown", {}),
            ):
                with pytest.raises(ValueError):
                    session.append(block)
                assert session.export() == snapshot
            session.append(Thinking("pending"))
            with pytest.raises(ValueError, match="Incomplete"):
                await session.generate()
            assert len(sent) == 2

    asyncio.run(run())


def check_production_lookup(transport, route, profile):
    """Replay discovery through the copyable production config on the same mock route."""
    cls = {
        "chat_completion": ChatCompletion,
        "responses": Responses,
        "messages": Messages,
    }[transport]

    def open_client(selected):
        return cls(
            base_url=f"https://{route}.invalid",
            model="demo",
            api_key="test",
            profile=selected,
        )

    def configure(**options):
        # Tool names come from the application. Policies must already match.
        names = options.pop("deferred_tools", frozenset())
        assert replace(profile, **options) == profile
        return replace(profile, deferred_tools=names)

    probe = late_result(client=transport != "messages")
    (finding,) = asyncio.run(Evaluator(configure)(open_client, [probe], seed=911))
    assert finding.status == Status.SUPPORTED


@pytest.mark.parametrize("transport", PROFILES)
@pytest.mark.parametrize("focused", [True, False])
def test_cli_profiles_are_copyable_and_independent(
    transport, focused, tmp_path, monkeypatch, capsys
):
    examples = PACKAGE / "examples"
    monkeypatch.syspath_prepend(str(examples))
    monkeypatch.setattr(
        importlib.import_module("_connection"),
        "connection",
        lambda name: {
            "BASE_URL": f"https://{name}.invalid",
            "API_KEY": "secret-token",
            "MODEL_ID": "demo",
        },
    )
    endpoints = {"direct": NativeEndpoint(), "proxy": NativeEndpoint()}
    servers = {"direct": Endpoint(), "proxy": Endpoint(drop=True)}

    def wire(request):
        route = request.url.host.split(".")[0]
        body = json.loads(request.content)
        if transport == "messages":
            return servers[route](body)
        if transport == "responses":
            if route == "proxy":
                for item in body["input"]:
                    if item.get("summary") == []:
                        item.pop("content", None)
            return endpoints[route](body)
        for item in body["messages"]:
            item.pop("reasoning" if route == "direct" else "reasoning_content", None)
        return reference(body)

    real_client = httpx.AsyncClient

    def client(**kwargs):
        kwargs["transport"] = httpx.MockTransport(wire)
        return real_client(**kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", client)
    md, report = tmp_path / "report.md", tmp_path / "report.json"
    path = examples / "probe.py"
    names = {
        "chat_completion": ["replay_text_reasoning", "replay_text_reasoning_content"],
        "responses": [
            "replay_text_content",
            "replay_text_content_only",
            "previous_response_id",
        ],
        "messages": ["reference_late_result"],
    }[transport]
    if transport != "messages":
        names += ["client_visibility", "client_types", "client_call", "client_result"]
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(path),
            "--transport",
            transport,
            "--connection",
            "direct",
            "proxy",
            *(["--tune"] if focused else ["--repeat", "2", "--only", *names]),
            "--json",
            str(report),
            "--markdown",
            str(md),
        ],
    )
    with pytest.raises(SystemExit) as ex:
        runpy.run_path(str(path), run_name="__main__")
    assert ex.value.code == 0
    data = json.loads(report.read_text())
    assert data["repeat"] == 2
    targets = data["targets"]
    output = capsys.readouterr().out
    markdown = md.read_text()
    assert "| Probe | Strength | direct | proxy |" in markdown
    for private in (
        "secret-token",
        ".invalid",
        "private test trace",
        "private-call",
        "private-message",
        "resp_private_test",
        "hidden test material",
    ):
        assert private not in markdown + report.read_text() + output
    for name, target in targets.items():
        if focused:
            selected = {f["probe"] for f in target["findings"]}
            assert selected == set(tuning_probes(transport))
            assert "previous_response_id" not in selected
            assert all("cache" not in name for name in selected)
        config = target["profile"]
        snippet = profile_example(transport, config)
        assert snippet in markdown and snippet in output
        assert "ProbeProfile" not in snippet
        assert all(f["strength"] and f["limit"] for f in target["findings"])
        instance = PROFILES[transport](**config)
        cls = type(instance)
        assert f"from {cls.__module__} import {cls.__name__}" in snippet
        if transport == "messages":
            assert isinstance(instance, MessagesProfile)
            assert instance.late_tools == ("defer" if name == "direct" else "reject")
        else:
            assert isinstance(instance, (ChatCompletionProfile, ResponsesProfile))
            assert instance.tool_loading_policy == "client"
            if transport == "responses":
                assert isinstance(instance, ResponsesProfile)
                assert instance.omit_empty_reasoning_summary == (name == "proxy")
                assert not instance.use_previous_response_id
            else:
                assert isinstance(instance, ChatCompletionProfile)
                assert instance.reasoning_field == (
                    "reasoning_content" if name == "direct" else "reasoning"
                )
        compile(snippet, "<example>", "exec")
        if not isinstance(instance, MessagesProfile) or instance.late_tools == "defer":
            check_production_lookup(transport, name, instance)
