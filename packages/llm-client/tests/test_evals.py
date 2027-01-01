"""Drive the real ledger, profile, HTTP encoding and decoder with synthetic servers."""

import asyncio
import json
import re
from dataclasses import asdict
from pathlib import Path

import httpx
import pytest

from llk_stack.llm_client.backends.chat_completion import ChatCompletion
from llk_stack.llm_client.evals.chat_completion import PROBES, select
from llk_stack.llm_client.evals.runner import Status, evaluate
from llk_stack.llm_client.profiles.probe import ProbeProfile

from .discovery import discovery


def reply(text=None, *, finish="stop", usage=None, **fields):
    return httpx.Response(
        200,
        json={
            "choices": [
                {
                    "finish_reason": finish,
                    "message": {"role": "assistant", "content": text, **fields},
                }
            ],
            "usage": usage,
        },
    )


def call(*functions):
    calls = []
    for i, function in enumerate(functions):
        schema = function["parameters"]
        args = {k: v["enum"][0] for k, v in schema["properties"].items()}
        calls.append(
            {
                "type": "function",
                "id": f"id_{i}",
                "function": {"name": function["name"], "arguments": json.dumps(args)},
            }
        )
    return reply(finish="tool_calls", tool_calls=calls)


def code(text):
    m = re.search(r"\b[A-F0-9]{10}\b", text)
    return m[0] if m else "UNKNOWN"


def reference(body, *, cache=None):
    """Use only the received wire fields. No knowledge of the runner's seed or answers."""
    if response := discovery(body, cache):
        return response
    messages = body["messages"]
    prompt = messages[-1]["content"]
    first = messages[0]["content"]
    assistant = next((m for m in messages if m["role"] == "assistant"), {})
    options = body.get("chat_template_kwargs", {})
    if first.startswith("Reply with exactly"):
        return reply(code(first))
    if prompt.startswith("Return the lookup label"):
        return reply(code(" ".join(m["content"] for m in messages)))
    if first.startswith("Return a JSON"):
        schema = (
            body.get("response_format", {}).get("json_schema", {}).get("schema", {})
        )
        return reply(
            json.dumps(
                {k: v["enum"][0] for k, v in schema.get("properties", {}).items()}
            )
        )
    if first.startswith("Repeat this entire"):
        target = first.split(": ")[-1]
        limit = body["max_tokens"]
        if limit in (1, 24):
            return reply(
                target[:limit], finish="length", usage={"completion_tokens": limit}
            )
        return reply(target.split(body.get("stop", ["!"])[0])[0])
    if first.startswith("Reference label"):
        hits = 1024 if cache is not None and first in cache else 0
        if cache is not None:
            cache.add(first)
        text = "READY" if prompt == "Reply with only READY." else code(first)
        if prompt.startswith("Return the reference label followed"):
            names = [
                t["function"]["name"]
                for t in body.get("tools", [])
                if not t["function"].get("defer_loading")
            ]
            text = " ".join([text, *names])
        return reply(
            text,
            usage={
                "prompt_tokens": 1500,
                "prompt_tokens_details": {"cached_tokens": hits},
            },
        )
    if re.match(r"What is [0-9]+ times ", first):
        a, b = map(int, re.findall(r"\d+", first))
        think = body.get("reasoning_effort") != "no_think" and options.get(
            "enable_thinking", True
        )
        return reply(
            str(a * b),
            **({"reasoning_content": "hidden test material"} if think else {}),
        )
    if "warehouse code" in first:
        data = assistant.get("content", "")
        if all(options.values()):
            data += assistant.get("reasoning", "") + assistant.get(
                "reasoning_content", ""
            )
        return reply(code(data) + (" 17" if assistant.get("tool_calls") else ""))
    tools = [
        t["function"]
        for t in body.get("tools", [])
        if not t["function"].get("defer_loading")
    ]
    if first.startswith("List the exact"):
        return reply(",".join(t["name"] for t in tools))
    if first.startswith("Copy the required"):
        if not tools or not tools[0]["parameters"].get("required"):
            return reply("No schema")
        params = tools[0]["parameters"]
        key = params["required"][0]
        return reply(key + " " + params["properties"][key]["enum"][0])
    if first.startswith("Copy the service"):
        return reply(code(tools[0]["description"]))
    if first.startswith("Look up the shipment") and messages[-1]["role"] == "tool":
        assert messages[-1]["tool_call_id"] == assistant["tool_calls"][0]["id"]
        return reply(json.loads(prompt)["code"])
    if first.startswith("Look up the parcel"):
        argument = json.loads(assistant["tool_calls"][0]["function"]["arguments"])[
            "code"
        ]
        return reply(code(assistant["content"]) + " " + argument)
    if first.startswith("Get both"):
        results = {
            m["tool_call_id"]: m["content"] for m in messages if m["role"] == "tool"
        }
        return reply(" ".join(results[c["id"]] for c in assistant["tool_calls"]))
    if first.startswith("Call the primary"):
        choice = body.get("tool_choice")
        if choice == "none":
            return reply(code(first))
        if choice:
            return call(
                next(t for t in tools if t["name"] == choice["function"]["name"])
            )
        return call(tools[0])
    if first.startswith("Search for"):
        content = messages[-2]["content"]
        if isinstance(content, list):
            found = content[0]["tools"]
        elif content.startswith("["):
            found = json.loads(content)
        else:
            found = []
        if prompt.startswith("Report only"):
            return reply(found[0]["function"]["name"] if found else "EMPTY")
        tools.extend(t["function"] for t in found)
        tools = [t for t in tools if t["name"] != "search_tools"]
    if first.startswith("Begin a parcel"):
        tools.extend(t["function"] for m in messages for t in m.get("tools", []))
    return call(*tools) if tools else reply("No tools")


def run(handler, *names, repeat=1, seed=123, cache_namespace=""):
    def wire(request):
        assert request.url.path == "/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer secret-token"
        return handler(json.loads(request.content))

    def client(profile):
        return ChatCompletion(
            base_url="https://test.invalid/v1",
            model="test",
            api_key="secret-token",
            profile=profile,
            transport=httpx.MockTransport(wire),
        )

    return asyncio.run(
        evaluate(
            client,
            select(names),
            seed=seed,
            repeat=repeat,
            cache_namespace=cache_namespace,
        )
    )


def test_reference_supports_every_probe():
    cache = set()
    findings = run(lambda body: reference(body, cache=cache))
    assert len(findings) == len(PROBES)
    assert all(r.status == Status.SUPPORTED for r in findings), [
        r for r in findings if r.status != Status.SUPPORTED
    ]
    assert all(a.evidence for r in findings for a in r.attempts)
    serialized = json.dumps([asdict(f) for f in findings])
    for hidden in ["secret-token", "test.invalid", "hidden test material"]:
        assert hidden not in serialized


@pytest.mark.parametrize(
    "probe,field",
    [
        ("tool_names", "tools"),
        ("parallel_calls", "tools"),
        ("tool_schema", "tools"),
        ("tool_schema_no_think", "tools"),
        ("tool_schema_visibility", "tools"),
        ("response_schema", "response_format"),
        ("stop_sequence", "stop"),
        ("tool_choice_named", "tool_choice"),
        ("tool_choice_none", "tool_choice"),
        ("reasoning_effort", "reasoning_effort"),
        ("reasoning_template", "chat_template_kwargs"),
        ("preserve_thinking", "chat_template_kwargs"),
        ("preserved_thinking", "chat_template_kwargs"),
    ],
)
def test_http_success_does_not_mask_dropped_request_fields(probe, field):
    def stripped(body):
        body.pop(field, None)
        return reference(body)

    assert run(stripped, probe)[-1].status == Status.NOT_OBSERVED


@pytest.mark.parametrize(
    "probe,field",
    [
        ("replay_tool_reasoning", "reasoning"),
        ("replay_tool_reasoning_content", "reasoning_content"),
        ("replay_declared_reasoning", "reasoning"),
        ("replay_declared_reasoning_content", "reasoning_content"),
        ("replay_text_reasoning", "reasoning"),
        ("replay_text_reasoning_content", "reasoning_content"),
        ("inline_tool", "tools"),
    ],
)
def test_hidden_answer_is_exclusive_to_one_message_field(probe, field):
    hits = []

    def stripped(body):
        for message in body["messages"]:
            if field in message:
                removed = message.pop(field)
                token = (
                    removed[0]["function"]["name"]
                    if field == "tools"
                    else code(removed)
                )
                if (
                    probe.startswith(("replay_declared_", "replay_tool_"))
                    and removed == "The assignment is complete."
                ):
                    continue
                assert token != "UNKNOWN" and token not in json.dumps(body)
                hits.append(token)
        return reference(body)

    assert run(stripped, probe)[-1].status == Status.NOT_OBSERVED
    assert len(hits) == 1


def test_gateway_can_drop_deferral_search_results_and_reorder_replies():
    def gateway(body):
        for t in body.get("tools", []):
            t["function"].pop("defer_loading", None)
        ids = iter(["call_x", "call_y"])
        for msg in body["messages"]:
            if isinstance(msg.get("content"), list):
                msg["content"] = ""
            if msg.get("tool_call_id") in ("call_x", "call_y"):
                msg["tool_call_id"] = next(ids)
        return reference(body)

    findings = run(
        gateway, "deferred_tool", "search_visibility", "search_call", "reversed_results"
    )
    assert all(f.status == Status.NOT_OBSERVED for f in findings[1:])


def test_failed_control_does_not_masquerade_as_a_feature_failure():
    def gateway(body):
        body.pop("tools", None)
        return reference(body)

    result = run(gateway, "deferred_tool")[-1]
    assert result.status == Status.INCONCLUSIVE
    assert len(result.attempts[0].evidence) == 1
    assert result.attempts[0].evidence[0].control


@pytest.mark.parametrize(
    "http_status,expected",
    [
        (400, Status.REJECTED),
        (422, Status.REJECTED),
        (401, Status.ERROR),
        (403, Status.ERROR),
        (429, Status.ERROR),
        (503, Status.ERROR),
    ],
)
def test_rejection_vs_outage_and_failure_isolation(http_status, expected):
    def server(body):
        if body["messages"][0]["role"] == "developer":
            return httpx.Response(http_status, text="secret-token")
        return reference(body)

    base, developer, late = run(server, "initial_developer", "late_system")
    assert (base.status, developer.status, late.status) == (
        Status.SUPPORTED,
        expected,
        Status.SUPPORTED,
    )
    assert "secret-token" not in repr(developer)


def test_unavailable_baseline_stops_requests():
    sent = []

    def offline(body):
        sent.append(body)
        raise httpx.ConnectError("secret-token")

    base, *others = run(offline)
    assert len(sent) == 1
    assert base.status == Status.ERROR and "secret-token" not in repr(base)
    assert all(x.status == Status.SKIPPED for x in others)


def test_repeat_and_pairing():
    codes = []

    def inconsistent(body):
        value = code(body["messages"][0]["content"])
        codes.append(value)
        return reply(value if len(codes) % 2 else "wrong")

    assert run(inconsistent, "text", repeat=2)[0].status == Status.INCONCLUSIVE
    run(inconsistent, "text", repeat=2)
    assert codes[:2] == codes[2:] and codes[0] != codes[1]
    run(inconsistent, "text", seed=456)
    assert codes[-1] not in codes[:4]


@pytest.mark.parametrize(
    "bad,status",
    [
        (reply("not complete", finish="length"), Status.INCONCLUSIVE),
        (reply("private text", finish="content_filter"), Status.INCONCLUSIVE),
        (httpx.Response(200, json={"choices": []}), Status.ERROR),
        (httpx.Response(200, text="secret-token"), Status.ERROR),
    ],
)
def test_incomplete_or_malformed_responses(bad, status):
    result = run(lambda _: bad, "text")[0]
    assert result.status == status


def test_profile_restricts_reserved_options():
    with pytest.raises(ValueError):
        ProbeProfile(request_options={"messages": []})
    with pytest.raises(ValueError):
        ProbeProfile(
            inline_tools=frozenset({"stock"}), deferred_tools=frozenset({"stock"})
        )


def test_unknown_probe_fails_before_network():
    with pytest.raises(ValueError, match="Unknown"):
        select(["bogus"])


def test_every_probe_has_a_method_and_decision_document():
    docs = Path(__file__).resolve().parents[1] / "docs" / "evals"
    index = (docs / "README.md").read_text()
    names = {p.name for p in PROBES}
    assert len(names) == len(PROBES)
    assert {p.stem for p in docs.glob("*.md")} == names | {"README"}
    for probe in PROBES:
        assert f"]({probe.name}.md)" in index
        page = (docs / f"{probe.name}.md").read_text()
        assert page.startswith(f"# {probe.description}\n")
        assert "## Method" in page and "## Decision" in page


@pytest.mark.parametrize("offline", [True, False])
def test_cli_compares_two_connections_without_leaking_values(
    tmp_path, monkeypatch, capsys, offline
):
    """Test the whole entry point with temporary named files and HTTPX's mock transport."""
    import importlib
    import runpy
    import sys
    from functools import partial

    from llk_stack.llm_client.backends import chat_completion

    examples = Path(__file__).resolve().parents[1] / "examples"
    monkeypatch.syspath_prepend(str(examples))
    settings = importlib.import_module("_connection")
    monkeypatch.setattr(
        settings, "connection", partial(settings.connection, directory=tmp_path)
    )
    (tmp_path / "connections").mkdir()
    for name in ("default", "direct"):
        path = tmp_path / "connections" / f"{name}.json"
        path.write_text(
            json.dumps(
                {
                    "API_KEY": f"secret-{name}",
                    "MODEL_ID": "test",
                    "BASE_URL": f"https://{name}.invalid",
                }
            )
        )

    payloads = {"default": [], "direct": []}
    cache = set()

    def server(request):
        name = request.url.host.split(".")[0]
        assert request.headers["authorization"] == f"Bearer secret-{name}"
        body = json.loads(request.content)
        if not body["messages"][0]["content"].startswith("Reference label"):
            payloads[name].append(request.content)
        assert body["temperature"] == 0
        if name == "default":
            if offline:
                return httpx.Response(502, text="secret-upstream")
            body.pop("tools", None)
        return reference(body, cache=cache)

    def client(**kwargs):
        return ChatCompletion(**kwargs, transport=httpx.MockTransport(server))

    monkeypatch.setattr(chat_completion, "ChatCompletion", client)
    output = tmp_path / "report.json"
    matrix = tmp_path / "report.md"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "probe.py",
            "--connection",
            "default",
            "direct",
            "--only",
            "tool_names",
            "reasoning_default",
            "identical_cache",
            "deferred_tool_cache",
            "output_budget",
            "--temperature",
            "0",
            "--repeat",
            "2",
            "--seed",
            "42",
            "--json",
            str(output),
            "--markdown",
            str(matrix),
        ],
    )
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(examples / "probe.py"), run_name="__main__")
    assert exit_info.value.code == int(offline)
    report = json.loads(output.read_text())
    assert report["seed"] == 42 and report["repeat"] == 2
    assert report["max_tokens"] == 2048
    assert report["targets"]["direct"]["findings"][-1]["status"] == "supported"
    assert "docs/evals/tool_names.md" in matrix.read_text()
    assert "Temperature 0.0" in matrix.read_text()
    assert "Reasoning in `reasoning_content`" in matrix.read_text()
    assert "0/1500 → 1024/1500" in matrix.read_text()
    assert "| Route | supported |" in matrix.read_text()
    assert (
        "| `deferred_tool_cache` | 2 | — | 0/1500 → 1024/1500 |" in matrix.read_text()
    )
    assert "24 |" in matrix.read_text()
    console = capsys.readouterr().out
    assert report["targets"]["direct"]["profile"]["reasoning_field"] is None
    if offline:
        assert report["targets"]["default"]["profile"] is None
        assert "No profile. Resolve the text baseline" in console
        assert matrix.read_text().count("profile = ChatCompletionProfile(") == 1
        # Only the direct route passed the unchanged-tool cache control.
        shared = [
            b
            for b in payloads["direct"]
            if not any(
                t["function"]["name"].startswith("stock_")
                for t in json.loads(b).get("tools", [])
            )
        ]
        assert len(payloads["direct"]) - len(shared) == 2
        assert payloads["default"] == shared[:2]
        assert report["targets"]["default"]["findings"][-1]["status"] == "skipped"
        assert "Comparison unavailable" in console
        assert "Comparison unavailable" in matrix.read_text()
        assert "Different verdicts" not in matrix.read_text()
        assert "skipped (0/2) | supported (2/2)" in matrix.read_text()
    else:
        # Only the direct route passed the unchanged-tool cache control.
        shared = [
            b
            for b in payloads["direct"]
            if not any(
                t["function"]["name"].startswith("stock_")
                for t in json.loads(b).get("tools", [])
            )
        ]
        assert len(payloads["direct"]) - len(shared) == 2
        assert payloads["default"] == shared
        assert report["targets"]["default"]["findings"][-1]["status"] == "not_observed"
        assert "not_observed (0/2) | supported (2/2)" in matrix.read_text()
        assert "default=not_observed" in console and "direct=supported" in console
        assert "Different verdicts" in matrix.read_text()
        assert "finish `stop`, calls 0" in matrix.read_text()
        assert "skipped` · requires stable_tool_cache" in matrix.read_text()
    for secret in ("secret-", "hidden test material", ".invalid", "Reply with exactly"):
        assert secret not in console + output.read_text() + matrix.read_text()


def test_no_evidence_from_reasoning_text_or_extra_prose():
    def echo(body):
        if body["messages"][0]["role"] == "system":
            label = code(body["messages"][0]["content"])
            return reply("I have it.", reasoning=label)
        return reference(body)

    assert run(echo, "initial_system")[-1].status == Status.NOT_OBSERVED


@pytest.mark.parametrize(
    "response",
    [
        reply("Here is the tool name"),
        reply(
            finish="tool_calls",
            tool_calls=[
                {
                    "type": "function",
                    "id": "call_a",
                    "function": {"name": "wrong", "arguments": "{}"},
                }
            ],
        ),
    ],
)
def test_synthetic_function_name_never_appears_in_messages(response):
    def no_tool(body):
        if "tools" in body:
            expected = body["tools"][0]["function"]["name"]
            assert expected not in json.dumps(body["messages"])
            return response
        return reference(body)

    assert run(no_tool, "tool_call")[-1].status == Status.NOT_OBSERVED


def test_invalid_or_missing_cache_telemetry_is_inconclusive():
    def no_stats(body):
        response = reference(body)
        if "Reference label" in body["messages"][0]["content"]:
            return reply(response.json()["choices"][0]["message"]["content"])
        return response

    assert run(no_stats, "prefix_cache")[-1].status == Status.INCONCLUSIVE


@pytest.mark.parametrize(
    "name",
    [
        "tool_names",
        "tool_description",
        "tool_schema",
        "parallel_calls",
        "response_schema",
    ],
)
def test_opaque_markers_cannot_leak_via_the_user_request(name):
    captured = []

    def inspect(body):
        if "tools" in body or "response_format" in body:
            prompt = json.dumps(body["messages"])
            metadata = json.dumps(body.get("tools") or body["response_format"])
            tokens = re.findall(r"[a-fA-F0-9]{10}", metadata)
            assert tokens and all(value not in prompt for value in tokens)
            captured.append(len(tokens))
        return reference(body)

    assert run(inspect, name)[-1].status == Status.SUPPORTED
    assert captured


@pytest.mark.parametrize(
    ("probe", "role", "position"),
    [
        ("history_user", "user", 0),
        ("history_assistant", "assistant", 1),
        ("initial_system", "system", 0),
        ("initial_developer", "developer", 0),
        ("late_system", "system", 2),
        ("late_developer", "developer", 2),
    ],
)
def test_lost_message_and_exact_role_position(probe, role, position):
    def gateway(body):
        messages = body["messages"]
        if len(messages) > 1:
            message = messages.pop(position)
            assert message["role"] == role
            assert code(message["content"]) not in json.dumps(messages)
        return reference(body)

    assert run(gateway, probe)[-1].status == Status.NOT_OBSERVED


def test_reordering_does_not_hide_independent_capabilities():
    def alphabetical(body):
        if "tools" in body:
            body["tools"].sort(key=lambda tool: tool["function"]["name"])
        return reference(body)

    _, names, order, defer = run(
        alphabetical, "tool_order", "tool_names", "deferred_tool"
    )
    assert names.status == defer.status == Status.SUPPORTED
    assert order.status == Status.NOT_OBSERVED


def test_partial_tool_metadata_and_reply_loss():
    def gateway(body):
        for tool in body.get("tools", []):
            tool["function"]["description"] = ""
            tool["function"]["parameters"]["properties"] = {}
        for message in body["messages"]:
            if message["role"] == "tool":
                message["content"] = '{"code":"REDACTED"}'
            for call in message.get("tool_calls", []):
                call["function"]["arguments"] = '{"code":"REDACTED"}'
        return reference(body)

    base, names, desc, single, schema, result, replay = run(
        gateway,
        "tool_names",
        "tool_description",
        "tool_call",
        "tool_schema",
        "tool_result",
        "assistant_call",
    )
    assert base.status == names.status == single.status == Status.SUPPORTED
    assert all(f.status == Status.NOT_OBSERVED for f in (desc, schema, result, replay))


def test_duplicate_parallel_ids_are_not_usable():
    def duplicate(body):
        response = reference(body)
        if "tools" not in body:
            return response
        calls = response.json()["choices"][0]["message"]["tool_calls"]
        calls[1]["id"] = calls[0]["id"]
        return reply(finish="tool_calls", tool_calls=calls)

    assert run(duplicate, "parallel_calls")[-1].status == Status.NOT_OBSERVED


def test_vanishing_output_fields_and_ignored_budget():
    def gateway(body):
        body["max_tokens"] = 1024
        data = reference(body).json()
        data["choices"][0]["message"].pop("reasoning_content", None)
        return httpx.Response(200, json=data)

    assert all(
        f.status == Status.NOT_OBSERVED
        for f in run(gateway, "reasoning_default", "output_limit")[1:]
    )


def test_separate_output_limit_from_minimum_budget():
    def minimum(body):
        body["max_tokens"] = max(16, body["max_tokens"])
        if body["max_tokens"] == 16:
            return reply("partial", finish="length", usage={"completion_tokens": 16})
        return reference(body)

    _, small, normal = run(minimum, "output_limit", "output_budget")
    assert small.status == Status.NOT_OBSERVED
    assert normal.status == Status.SUPPORTED


def test_token_budget_requires_usage_to_establish_exact_count():
    def missing_count(body):
        if body["max_tokens"] == 1:
            return reply("partial", finish="length")
        return reference(body)

    assert run(missing_count, "output_limit")[-1].status == Status.INCONCLUSIVE


def test_cache_namespace_isolates_only_cache_inputs():
    seen = []

    def inspect(body):
        seen.append(body["messages"][0]["content"])
        return reference(body)

    run(inspect, "prefix_cache", cache_namespace="direct")
    run(inspect, "prefix_cache", cache_namespace="default")
    assert seen[0] == seen[3]
    assert seen[1] == seen[2] != seen[4] == seen[5]


def test_cache_variants_use_distinct_conversation_shapes():
    history = []

    def inspect(body):
        if body["messages"][0]["content"].startswith("Reference label"):
            history.append(body["messages"])
        return reference(body)

    run(inspect, "prefix_cache", "identical_cache", "continuation_cache")
    a, b, c, d, e, f = history
    assert a[:-1] == b[:-1] and a[-1] != b[-1]
    assert a[-1]["content"][:-1] == b[-1]["content"][:-1]
    assert c == d
    assert f[:-2] == e and f[-2] == {"role": "assistant", "content": "READY"}
    assert len({a[0]["content"], c[0]["content"], e[0]["content"]}) == 3


def test_tool_cache_verifies_visibility_and_uses_a_fresh_parent_per_variant():
    cached = set()
    parents = set()

    def server(body):
        messages = body["messages"]
        first = messages[0]["content"]
        if not first.startswith("Reference label"):
            return reference(body)
        names = tuple(
            t["function"]["name"]
            for t in body["tools"]
            if not t["function"].get("defer_loading")
        )
        if messages[-1]["content"] == "Reply with only READY.":
            assert len(names) == 1
            assert first not in parents
            parents.add(first)
        else:
            assert first in parents
            assert messages[-2] == {"role": "assistant", "content": "READY"}
            assert all(n not in json.dumps(messages) for n in names)
        # Only a change in the rendered tool list invalidates this cache.
        key = first, names
        response = reference(body, cache={first} if key in cached else set())
        cached.add(key)
        return response

    _, stable, expanded, deferred = run(
        server, "stable_tool_cache", "expanded_tool_cache", "deferred_tool_cache"
    )
    assert len(parents) == 3
    assert stable.status == deferred.status == Status.SUPPORTED
    assert expanded.status == Status.NOT_OBSERVED


@pytest.mark.parametrize("strip_flag", [True, False])
def test_a_cache_hit_with_the_wrong_tools_cannot_pass(strip_flag):
    cache = set()

    def server(body):
        if len(body.get("tools", [])) == 2 and body["messages"][0][
            "content"
        ].startswith("Reference label"):
            if strip_flag:
                body["tools"][1]["function"].pop("defer_loading")
            else:
                body["tools"].pop()
        return reference(body, cache=cache)

    probe = "deferred_tool_cache" if strip_flag else "expanded_tool_cache"
    result = run(server, probe)[-1]
    assert result.attempts[0].evidence[-1].cached_tokens == 1024
    assert result.status == (Status.NOT_OBSERVED if strip_flag else Status.INCONCLUSIVE)


@pytest.mark.parametrize(
    ("prior", "warm", "expected"),
    [
        (1454, 1459, Status.INCONCLUSIVE),
        (None, 1459, Status.INCONCLUSIVE),
        (0, 1600, Status.INCONCLUSIVE),
        (0, 4, Status.NOT_OBSERVED),
        (0, 0, Status.NOT_OBSERVED),
        (40, 1430, Status.SUPPORTED),
    ],
)
def test_cache_requires_a_cold_start_and_a_substantial_hit(prior, warm, expected):
    counters = iter([prior, warm])

    def server(body):
        data = reference(body).json()
        if data["usage"]:
            data["usage"]["prompt_tokens_details"]["cached_tokens"] = next(counters)
        return httpx.Response(200, json=data)

    assert run(server, "prefix_cache")[-1].status == expected


def test_unused_declaration_can_change_replay_behavior():
    def only_when_tools_exist(body):
        if "tools" not in body:
            for msg in body["messages"]:
                msg.pop("reasoning_content", None)
        return reference(body)

    _, plain, declared = run(
        only_when_tools_exist,
        "replay_text_reasoning_content",
        "replay_declared_reasoning_content",
    )
    assert plain.status == Status.NOT_OBSERVED
    assert declared.status == Status.SUPPORTED


@pytest.mark.parametrize("key", ["reasoning", "reasoning_content"])
@pytest.mark.parametrize("context", ["declared", "tool"])
def test_replay_controls_keep_the_same_tool_message_fields(key, context):
    seen = []

    def server(body):
        if body.get("tools"):
            assert len(body["tools"]) == 1
            previous = body["messages"][1]
            fields = {"role", "content", key}
            if context == "tool":
                fields.add("tool_calls")
            assert set(previous) == fields
            seen.append((code(previous["content"]), code(previous[key])))
        return reference(body)

    assert run(server, f"replay_{context}_" + key)[-1].status == Status.SUPPORTED
    assert seen[0] == ("UNKNOWN", "UNKNOWN")
    assert seen[1][0] != "UNKNOWN" and seen[1][1] == "UNKNOWN"
    assert seen[2][0] == "UNKNOWN" and seen[2][1] not in ("UNKNOWN", seen[1][0])


@pytest.mark.parametrize("context", ["text", "declared", "tool"])
def test_replay_aliases_change_only_the_field_name(context):
    requests = []

    def server(body):
        if len(body["messages"]) > 1:
            requests.append(body)
        return reference(body)

    run(server, f"replay_{context}_reasoning", f"replay_{context}_reasoning_content")
    assert len(requests) == 6
    for first, second in zip(requests[:3], requests[3:], strict=True):
        assistant = first["messages"][1]
        if "reasoning" in assistant:
            assistant["reasoning_content"] = assistant.pop("reasoning")
        assert first == second


def test_preservation_flags_use_the_same_history_as_default_replay():
    targets = []

    def server(body):
        if len(body["messages"]) > 1 and "reasoning_content" in body["messages"][1]:
            targets.append(body["messages"])
        return reference(body)

    run(
        server,
        "replay_text_reasoning_content",
        "preserve_thinking",
        "preserved_thinking",
    )
    assert len(targets) == 5
    assert all(request == targets[0] for request in targets)


def test_reading_schema_and_making_call_are_independent_with_identical_declarations():
    declarations = []

    def server(body):
        if body.get("tools"):
            declarations.append(body["tools"])
            if body["messages"][0]["content"].startswith(
                "Call the parcel"
            ) and not body.get("reasoning_effort"):
                return reply(json.dumps(body["tools"]))
        return reference(body)

    _, read, call_result, no_think = run(
        server, "tool_schema_visibility", "tool_schema", "tool_schema_no_think"
    )
    assert read.status == Status.SUPPORTED
    assert call_result.status == Status.NOT_OBSERVED
    assert "all markers in text" in call_result.attempts[0].detail
    assert no_think.status == Status.SUPPORTED
    assert (
        len(declarations) == 3 and declarations[0] == declarations[1] == declarations[2]
    )


def test_no_think_schema_requires_absence_of_exposed_reasoning():
    def server(body):
        res = reference(body)
        if body.get("tools"):
            data = res.json()
            data["choices"][0]["message"]["reasoning_content"] = "still present"
            return httpx.Response(200, json=data)
        return res

    _, normal, no_think = run(server, "tool_schema", "tool_schema_no_think")
    assert normal.status == Status.SUPPORTED
    assert no_think.status == Status.NOT_OBSERVED


def test_dependency_outcomes_are_local_to_each_repeat():
    requests = []

    def server(body):
        requests.append(body)
        if len(requests) == 3:
            return reply("missing names")
        return reference(body)

    baseline, names, order, description = run(
        server, "tool_order", "tool_description", repeat=2
    )
    assert baseline.status == description.status == Status.SUPPORTED
    assert names.status == order.status == Status.INCONCLUSIVE
    assert order.attempts[0].status == Status.SKIPPED
    assert not order.attempts[0].evidence
    assert order.attempts[1].status == Status.SUPPORTED
    assert len(requests) == 8


@pytest.mark.parametrize("content", ["{", "[]", '{"BASE_URL":42}', '{"BASE_URL":"  "}'])
def test_invalid_connection_is_rejected(tmp_path, content):
    from examples._connection import connection

    (tmp_path / "connections").mkdir()
    (tmp_path / "connections/default.json").write_text(content)
    with pytest.raises(ValueError, match="default.json"):
        connection("default", tmp_path)
