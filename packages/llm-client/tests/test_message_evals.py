"""Synthetic Messages endpoints that know only the received wire fields."""

import asyncio
import importlib
import json
import re
import runpy
import sys
from dataclasses import asdict
from pathlib import Path

import httpx
import pytest

from llk_stack.llm_client.backends.messages import Messages
from llk_stack.llm_client.evals.messages import PROBES, evaluate, select
from llk_stack.llm_client.evals.runner import Status


def marker(text, missing="UNKNOWN"):
    found = re.search(r"\b[A-F0-9]{10}\b", text)
    return found[0] if found else missing


class Endpoint:
    """Render eager tools at the start and resolve references at the result."""

    def __init__(self, *, hoist=False, drop=False, duplicate=False, base_tokens=200):
        self.prefixes = set()
        self.hoist = hoist
        self.drop = drop
        self.duplicate = duplicate
        self.base_tokens = base_tokens

    def __call__(self, body):
        assert not {
            "input",
            "max_output_tokens",
            "response_format",
            "stop",
            "reasoning_effort",
            "parallel_tool_calls",
            "chat_template_kwargs",
        }.intersection(body)
        messages = body["messages"]
        assert messages[0]["role"] == "user" and body["max_tokens"] > 0
        parts = [p for m in messages for p in m["content"]]
        texts = [p["text"] for p in parts if p["type"] == "text"]
        first, last = texts[0], texts[-1]
        results = {
            p["tool_use_id"]: p["content"] for p in parts if p["type"] == "tool_result"
        }
        calls = [p for p in parts if p["type"] == "tool_use"]
        assert set(results) == {p["id"] for p in calls}
        tools = body.get("tools", [])
        assert all("input_schema" in f and "function" not in f for f in tools)
        eager = [f for f in tools if not f.get("defer_loading")]
        references = [
            ref["tool_name"]
            for output in results.values()
            if isinstance(output, list)
            for ref in output
            if ref["type"] == "tool_reference"
        ]
        loaded = [
            f
            for f in tools
            if f["name"] in references and f not in eager and not self.drop
        ]
        available = eager + loaded
        prefix = available if self.hoist else eager
        # An expanded result can itself be the long span that is reused.
        long_result = tuple(
            f["name"] for f in loaded if f["description"].count(" spare") >= 1024
        )
        key = (first, tuple((f["name"], f["description"]) for f in prefix), long_result)
        size = (1500 if len(first) > 2000 else self.base_tokens) + sum(
            t["description"].count(" spare")
            for t in available + (loaded if self.duplicate else [])
        )
        cached = size - 1 if key in self.prefixes and size >= 1024 else 0
        self.prefixes.add(key)
        thinking = body.get("thinking", {}).get("type") != "disabled"
        choice = body.get("tool_choice", {})
        mode = choice.get("type")

        def answer(value="", *, invoke=(), length=None, stop=None):
            content = []
            if thinking:
                content.append(
                    {
                        "type": "thinking",
                        "thinking": "private test trace",
                        "signature": "signed-test",
                    }
                )
            if invoke:
                for i, tool in enumerate(invoke, len(calls)):
                    args = {
                        k: p["enum"][0] if "enum" in p else marker(tool["description"])
                        for k, p in tool["input_schema"].get("properties", {}).items()
                    }
                    if tool["name"] == "invoke_tool" and results:
                        found = json.loads(results[calls[0]["id"]])
                        field = found["input_schema"]["required"][0]
                        args = {
                            "name": found["name"],
                            "arguments": {field: marker(found["description"])},
                        }
                    content.append(
                        {
                            "type": "tool_use",
                            "id": f"private-call-{i}",
                            "name": tool["name"],
                            "input": args,
                        }
                    )
            else:
                content.append({"type": "text", "text": value})
            reason = (
                "tool_use"
                if invoke
                else "max_tokens"
                if length
                else "stop_sequence"
                if stop
                else "end_turn"
            )
            return httpx.Response(
                200,
                json={
                    "id": "private-message",
                    "type": "message",
                    "role": "assistant",
                    "content": content,
                    "stop_reason": reason,
                    "stop_sequence": stop,
                    "usage": {
                        "input_tokens": size - cached,
                        "cache_read_input_tokens": cached,
                        "output_tokens": length or 40,
                    },
                },
            )

        if first.startswith("Reply with exactly"):
            return answer(marker(first))
        if first.startswith("List the exact"):
            return answer(",".join(t["name"] for t in available))
        if first.startswith("Search for the parcel"):
            return answer(marker(" ".join(t["description"] for t in available), "NONE"))
        if first.startswith("Search the catalog once"):
            return answer(" ".join(marker(t["description"]) for t in available[1:]))
        if last.startswith("First search once"):
            return answer(invoke=available[1:] if calls else available[:1])
        if any(t.startswith("Use the search function") for t in texts):
            if not calls:
                return answer(invoke=available[:1])
            if len(calls) == 2:
                return answer(results[calls[-1]["id"]])
            return answer(invoke=available[1:])
        if first.startswith("Reference label"):
            if last == "Reply with only READY.":
                return answer("READY")
            value = marker(first)
            if last.startswith("Return the reference label followed"):
                value = " ".join([value, *(f["name"] for f in available)])
            return answer(value)
        if "lookup label" in " ".join(texts):
            return answer(
                marker(" ".join(texts + [p["text"] for p in body.get("system", [])]))
            )
        if first.startswith("Return a JSON"):
            schema = body.get("output_config", {}).get("format", {})
            if not schema:
                return answer("{}")
            assert schema["type"] == "json_schema"
            return answer(
                json.dumps(
                    {k: v["enum"][0] for k, v in schema["schema"]["properties"].items()}
                )
            )
        if first.startswith("Repeat this entire"):
            line = first.split(": ")[-1]
            limit = body["max_tokens"]
            if limit in (1, 24):
                return answer(line[:limit], length=limit)
            if "stop_sequences" in body:
                stop = body["stop_sequences"][0]
                return answer(line.split(stop)[0], stop=stop)
            return answer(line)
        if re.match(r"What is [0-9]+ times ", first):
            a, b = map(int, re.findall(r"\d+", first))
            return answer(str(a * b))
        if "warehouse code" in first:
            data = " ".join(
                p.get("text", p.get("thinking", ""))
                for m in messages
                if m["role"] == "assistant"
                for p in m["content"]
            )
            return answer(marker(data) + (" 17" if calls else ""))
        if first.startswith("Copy the service"):
            return answer(marker(available[0]["description"]))
        if first.startswith("Copy the required"):
            schema = available[0]["input_schema"]
            key = schema["required"][0]
            return answer(key + " " + schema["properties"][key]["enum"][0])
        if first.startswith("Look up the shipment") and results:
            return answer(json.loads(results[calls[0]["id"]])["code"])
        if first.startswith("Look up the parcel"):
            return answer(marker(texts[1]) + " " + calls[0]["input"]["code"])
        if first.startswith("Get both"):
            return answer(" ".join(results[c["id"]] for c in calls))
        if first.startswith("Call the primary"):
            if mode == "none":
                return answer(marker(first))
            if mode == "tool":
                return answer(
                    invoke=[f for f in available if f["name"] == choice["name"]]
                )
            return answer(invoke=available[:1])
        if first.startswith("Reply only with") and mode != "any":
            return answer(marker(first))
        if choice.get("disable_parallel_tool_use"):
            return answer(invoke=available[:1])
        return answer(invoke=available)


def run(*names, edit=None, alter=None, cache_namespace="test", **options):
    requests = []
    server = Endpoint(**options)

    def wire(request):
        assert request.url.path == "/v1/messages"
        body = json.loads(request.content)
        requests.append(body)
        if edit:
            edit(body)
        response = server(body)
        if alter:
            data = response.json()
            alter(data)
            return httpx.Response(200, json=data)
        return response

    def client(profile):
        return Messages(
            base_url="https://test.invalid",
            model="test",
            api_key="secret-key",
            profile=profile,
            transport=httpx.MockTransport(wire),
        )

    findings = asyncio.run(
        evaluate(client, select(names), seed=727, cache_namespace=cache_namespace)
    )
    return findings, requests


def test_messages_catalog_through_native_http():
    findings, requests = run()
    assert len(findings) == len(PROBES)
    assert [(f.probe, f.status) for f in findings if f.status != Status.SUPPORTED] == [
        ("expanded_tool_cache", Status.NOT_OBSERVED)
    ]
    assert len(requests) == sum(len(f.attempts[0].evidence) for f in findings)
    data = json.dumps([asdict(f) for f in findings])
    for secret in (
        "secret-key",
        "test.invalid",
        "private test trace",
        "signed-test",
        "private-message",
        "private-call",
    ):
        assert secret not in data


def test_catalog_documentation():
    docs = Path(__file__).resolve().parents[1] / "docs" / "evals" / "messages"
    index = (docs / "README.md").read_text()
    assert len({p.name for p in PROBES}) == len(PROBES)
    for p in PROBES:
        page = docs / f"{p.name}.md"
        if not page.exists():
            page = docs / ".." / page.name
        assert f"[`{p.name}`]({page.relative_to(docs)})" in index
        body = page.read_text()
        assert body.startswith(f"# {p.description}\n")
        assert "## Method\n" in body and "## Decision\n" in body
    assert f"All {len(PROBES)} probes" in index
    assert f"sends {len(run()[1])} sequential model requests" in index


@pytest.mark.parametrize(
    "probe,key",
    [
        ("initial_system", "system"),
        ("tool_names", "tools"),
        ("response_schema", "output_config"),
        ("stop_sequence", "stop_sequences"),
        ("thinking_control", "thinking"),
        ("tool_choice_named", "tool_choice"),
        ("tool_choice_required", "tool_choice"),
        ("tool_choice_none", "tool_choice"),
        ("parallel_tool_calls", "tool_choice"),
    ],
)
def test_discarded_fields_do_not_pass(probe, key):
    findings, _ = run(probe, edit=lambda body: body.pop(key, None))
    assert findings[-1].status == Status.NOT_OBSERVED


@pytest.mark.parametrize(
    "probe",
    ["replay_text_thinking", "replay_declared_thinking", "replay_tool_thinking"],
)
def test_dropped_synthetic_thinking_cannot_pass(probe):
    def drop(body):
        for message in body["messages"]:
            message["content"] = [
                p for p in message["content"] if p["type"] != "thinking"
            ]

    assert run(probe, edit=drop)[0][-1].status == Status.NOT_OBSERVED


@pytest.mark.parametrize(
    "probe",
    [
        "reference_visibility",
        "reference_result",
        "reference_cache",
        "reference_late_cache",
        "reference_continuation_cache",
        "reference_cost",
        "reference_prefix_cache",
    ],
)
def test_dropped_references_cannot_look_like_discovery(probe):
    assert run(probe, drop=True)[0][-1].status != Status.SUPPORTED


@pytest.mark.parametrize(
    "probe",
    [
        "reference_visibility",
        "reference_result",
        "reference_cache",
        "reference_cost",
        "reference_prefix_cache",
    ],
)
def test_ignored_defer_loading_cannot_prove_prefix_preservation(probe):
    def eager(body):
        for tool in body.get("tools", []):
            tool.pop("defer_loading", None)

    assert run(probe, edit=eager)[0][-1].status != Status.SUPPORTED


def test_hidden_token_appears_only_in_description_and_result_links_real_calls():
    findings, requests = run("reference_result")
    assert findings[-1].status == Status.SUPPORTED
    search, load, finish = requests[-3:]
    assert search["tools"] == load["tools"] == finish["tools"]
    tool = search["tools"][1]
    token = marker(tool["description"])
    assert token != "UNKNOWN" and tool["defer_loading"] is True
    assert token not in json.dumps(tool["input_schema"])
    assert token not in json.dumps(load["messages"])
    assert load["messages"][-1]["content"] == [
        {
            "type": "tool_result",
            "tool_use_id": "private-call-0",
            "content": [{"type": "tool_reference", "tool_name": tool["name"]}],
        }
    ]
    result = finish["messages"][-1]["content"][0]
    assert result["tool_use_id"] == "private-call-1"
    assert result["content"] not in json.dumps(load)
    assert finish["messages"][-2]["content"][0]["signature"] == "signed-test"


def test_late_registration_and_hoisting_have_opposite_cache_outcomes():
    for hoist in [False, True]:
        findings, requests = run(
            "reference_late_cache", "reference_prefix_cache", hoist=hoist
        )
        assert len(requests[1]["tools"]) == 1 and len(requests[2]["tools"]) == 2
        assert requests[2]["tools"][1]["defer_loading"]
        assert [f.status for f in findings[1:]] == [
            Status.NOT_OBSERVED if hoist else Status.SUPPORTED
        ] * 2
        assert (
            len({r["messages"][0]["content"][0]["text"] for r in requests[3::2]}) == 5
        )


@pytest.mark.parametrize("mode", ["missing", "ambiguous", "always", "negative"])
def test_cache_claim_requires_valid_unambiguous_counters(mode):
    def disturb(data):
        usage = data["usage"]
        if mode == "missing":
            del usage["cache_read_input_tokens"]
        elif mode == "always":
            usage.update(input_tokens=1, cache_read_input_tokens=1499)
        elif usage["cache_read_input_tokens"] > 0:
            usage.update(
                input_tokens=800,
                cache_read_input_tokens=700 if mode == "ambiguous" else -1,
            )

    findings, _ = run(
        "reference_cache",
        "reference_late_cache",
        "reference_prefix_cache",
        alter=disturb,
    )
    assert all(f.status == Status.INCONCLUSIVE for f in findings[1:])


def test_lookup_continuation_measures_the_new_description():
    finding, requests = run("reference_continuation_cache")
    assert finding[-1].status == Status.SUPPORTED
    _, search, lookup, finish = requests
    assert len(search["tools"]) == 1
    assert lookup["tools"] == finish["tools"]
    assert lookup["tools"][1]["description"].count(" spare") == 1400
    assert lookup["messages"] == finish["messages"][:-2]
    assert finish["messages"][-1]["content"][0]["content"] not in json.dumps(lookup)


@pytest.mark.parametrize(
    "base,padding,expected",
    [(686, 2904, Status.SUPPORTED), (3000, 4096, Status.INCONCLUSIVE)],
)
def test_long_search_prompt_scales_the_lookup_but_keeps_the_cold_guard(
    base, padding, expected
):
    findings, requests = run("reference_continuation_cache", base_tokens=base)
    assert requests[2]["tools"][1]["description"].count(" spare") == padding
    assert findings[-1].status == expected


@pytest.mark.parametrize(
    "mode,expected",
    [
        ("search_only", Status.NOT_OBSERVED),
        ("missing", Status.INCONCLUSIVE),
        ("short", Status.INCONCLUSIVE),
        ("wrong_code", Status.INCONCLUSIVE),
        ("warm_load", Status.INCONCLUSIVE),
    ],
)
def test_lookup_continuation_cannot_pass_from_search_alone(mode, expected):
    def alter(data):
        usage = data["usage"]
        if usage["input_tokens"] > 1024 and mode == "warm_load":
            usage.update(input_tokens=600, cache_read_input_tokens=1000)
        if usage["cache_read_input_tokens"] == 1599:
            if mode == "search_only":
                usage.update(input_tokens=1400, cache_read_input_tokens=200)
            if mode == "missing":
                del usage["cache_read_input_tokens"]
            if mode == "wrong_code":
                data["content"][-1]["text"] = "guess"

    def edit(body):
        if mode == "short" and len(body.get("tools", [])) == 2:
            tool = body["tools"][1]
            tool["description"] = tool["description"].replace(" spare", "")

    finding, _ = run("reference_continuation_cache", alter=alter, edit=edit)
    assert finding[-1].status == expected


def test_description_cost_uses_one_lookup_per_route():
    def lookup_names(route):
        _, requests = run("reference_cost", cache_namespace=route)
        assert len(requests) == 7
        (name,) = {r["tools"][-1]["name"] for r in requests[1:]}
        return name

    assert lookup_names("direct") != lookup_names("gateway")


def test_description_cost_distinguishes_double_rendering_and_missing_counters():
    assert run("reference_cost", duplicate=True)[0][-1].status == Status.NOT_OBSERVED

    def drop(data):
        del data["usage"]["input_tokens"]

    assert run("reference_cost", alter=drop)[0][-1].status == Status.INCONCLUSIVE


def test_dispatcher_keeps_the_request_tools_fixed_and_needs_the_returned_token():
    findings, requests = run("dispatch_cache", drop=True, hoist=True)
    assert findings[-1].status == Status.SUPPORTED
    search, dispatch = requests[-2:]
    assert search["tools"] == dispatch["tools"]
    assert [tool["name"] for tool in dispatch["tools"]] == [
        "search_tools",
        "invoke_tool",
    ]
    found = json.loads(dispatch["messages"][-1]["content"][0]["content"])
    assert found["name"] not in json.dumps(search)
    assert marker(found["description"]) not in json.dumps(search)

    def remove_token(body):
        for part in body["messages"][-1]["content"]:
            if part["type"] == "tool_result":
                info = json.loads(part["content"])
                info["description"] = "No access token."
                part["content"] = json.dumps(info)

    assert run("dispatch_cache", edit=remove_token)[0][-1].status == Status.INCONCLUSIVE


def test_cli_routes_and_sanitized_reports(tmp_path, monkeypatch, capsys):
    from llk_stack.llm_client.backends import messages

    examples = Path(__file__).resolve().parents[1] / "examples"
    monkeypatch.syspath_prepend(str(examples))
    monkeypatch.setattr(
        importlib.import_module("_connection"),
        "connection",
        lambda name: {
            "BASE_URL": f"https://{name}.invalid/v1/",
            "API_KEY": "credential",
            "MODEL_ID": "model",
        },
    )
    direct, proxy = Endpoint(), Endpoint(hoist=True)

    def handle(request):
        body = json.loads(request.content)
        assert body["temperature"] == 0
        assert body["model"] == "alternate"
        assert request.extensions["timeout"]["read"] == 600
        assert request.headers["x-api-key"] == "credential"
        if request.url.host == "proxy.invalid":
            assert request.url.path == "/anthropic/v1/messages"
            return proxy(body)
        assert request.url.path == "/v1/messages"
        return direct(body)

    def client(**kwargs):
        return Messages(**kwargs, transport=httpx.MockTransport(handle))

    monkeypatch.setattr(messages, "Messages", client)
    path = examples / "probe.py"
    md, report = tmp_path / "report.md", tmp_path / "report.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(path),
            "--connection",
            "direct",
            "proxy",
            "--transport",
            "messages",
            "--bifrost",
            "proxy",
            "--model",
            "alternate",
            "--timeout",
            "600",
            "--temperature",
            "0",
            "--seed",
            "835",
            "--only",
            "reference_prefix_cache",
            "reference_cost",
            "reference_cache",
            "reference_continuation_cache",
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
    assert data["transport"] == "messages"
    assert {target["model"] for target in data["targets"].values()} == {"alternate"}
    assert data["targets"]["proxy"]["findings"][1]["status"] == "not_observed"
    assert data["targets"]["direct"]["findings"][1]["status"] == "supported"
    matrix = md.read_text()
    assert "Messages capability comparison" in matrix
    assert "docs/evals/messages/reference_cache.md" in matrix
    assert "| `reference_continuation_cache` | 1 | 0/1600 → 1599/1600 |" in matrix
    assert "| 1 | absent | 0/1500 → 1499/1500 | 0/1500 → 0/1500 |" in matrix
    assert "| 1 | hidden | 0/200 → 0/200 (+0)" in matrix
    assert "| 1 | loaded | 0/200 → 0/456 (+256)" in matrix
    output = matrix + report.read_text() + capsys.readouterr().out
    for private in (
        "credential",
        ".invalid",
        "private test trace",
        "signed-test",
        "private-call",
        "private-message",
        "Use the search function",
    ):
        assert private not in output


def test_cli_rejects_unknown_routes_before_reading_credentials(monkeypatch, capsys):
    examples = Path(__file__).resolve().parents[1] / "examples"
    monkeypatch.syspath_prepend(str(examples))
    monkeypatch.setattr(
        importlib.import_module("_connection"),
        "connection",
        lambda _: pytest.fail("unexpected connection"),
    )
    path = examples / "probe.py"
    for args in [
        ["--transport", "messages", "--only", "search_cache"],
        ["--transport", "messages", "--connection", "direct", "--bifrost", "other"],
        ["--transport", "responses", "--connection", "other", "--bifrost", "other"],
        ["--transport", "messages", "--model", "  "],
        ["--transport", "messages", "--timeout", "nan"],
        ["--transport", "messages", "--timeout", "0"],
    ]:
        monkeypatch.setattr(sys, "argv", [str(path), *args])
        with pytest.raises(SystemExit) as ex:
            runpy.run_path(str(path), run_name="__main__")
        assert ex.value.code == 2
    monkeypatch.setattr(sys, "argv", [str(path), "--transport", "messages", "--list"])
    runpy.run_path(str(path), run_name="__main__")
    assert [line.split()[0] for line in capsys.readouterr().out.splitlines()] == [
        p.name for p in PROBES
    ]
