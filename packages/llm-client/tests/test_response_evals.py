"""Black-box tests of the Responses probes using only their HTTP requests."""

import asyncio
import json
import re
from dataclasses import asdict
from pathlib import Path

import httpx
import pytest

from llk_stack.llm_client.backends.responses import Responses
from llk_stack.llm_client.evals.responses import PROBES, evaluate, select
from llk_stack.llm_client.evals.runner import Status

from .discovery import discovery


def marker(text):
    match = re.search(r"\b[A-F0-9]{10}\b", text)
    return match[0] if match else "UNKNOWN"


def text(item):
    return "".join(p["text"] for p in item.get("content", []))


def answer(value="", *, calls=(), channel=None, usage=None, truncated=False):
    items = []
    if channel:
        part = "reasoning_text" if channel == "content" else "summary_text"
        items.append(
            {
                "type": "reasoning",
                channel: [{"type": part, "text": "private test trace"}],
            }
        )
    for index, tool in enumerate(calls):
        properties = tool["parameters"]["properties"]
        args = {k: p["enum"][0] for k, p in properties.items()}
        items.append(
            {
                "type": "function_call",
                "call_id": f"call_{index}",
                "id": f"item_{index}",
                "name": tool["name"],
                "arguments": json.dumps(args),
            }
        )
    if not calls:
        items.append(
            {
                "type": "message",
                "id": "msg_synthetic",
                "role": "assistant",
                "content": [{"type": "output_text", "text": value}],
            }
        )
    return httpx.Response(
        200,
        json={
            "object": "response",
            "id": "resp_private_test",
            "status": "incomplete" if truncated else "completed",
            "incomplete_details": {"reason": "max_output_tokens"}
            if truncated
            else None,
            "output": items,
            "usage": usage,
        },
    )


class NativeEndpoint:
    """Decide each answer from the supplied item history. Has no access to the seed."""

    def __init__(self, *, hoist=True, echo=True, demote=True):
        self.stored = {}
        self.cache = set()
        self.hoist = hoist
        self.echo = echo
        self.demote = demote

    def __call__(self, body):
        if response := discovery(body, self.cache):
            return response
        assert not {
            "max_tokens",
            "messages",
            "response_format",
            "reasoning_effort",
            "chat_template_kwargs",
        }.intersection(body)
        items = body["input"]
        assert items
        assert all("function" not in t for t in body.get("tools", []))
        for item in items:
            if item["type"] == "message":
                part = "output_text" if item["role"] == "assistant" else "input_text"
                assert all(p["type"] == part for p in item["content"])
        first, last = text(items[0]), text(items[-1])
        tools = [
            t
            for t in body.get("tools", [])
            if not t.get("defer_loading") and t["type"] == "function"
        ]
        for item in items:
            if item["type"] == "additional_tools":
                assert item["role"] == "developer"
                tools.extend(item["tools"])
        names = [t["name"] for t in tools]
        if first.startswith("Reply with exactly"):
            return answer(marker(first))
        if first.startswith("Begin record"):
            record = items[-2]
            key = (first, "user" if self.demote else record["role"], text(record))
            hits = 1499 if key in self.cache else 0
            self.cache.add(key)
            return answer(
                marker(text(record)),
                usage={
                    "input_tokens": 1500,
                    "input_tokens_details": {"cached_tokens": hits},
                },
            )
        if last.startswith("Return the lookup label"):
            return answer(marker(" ".join(text(i) for i in items)))
        if first.startswith("Return a JSON"):
            fmt = body.get("text", {}).get("format", {})
            if not fmt:
                return answer("{}")
            assert fmt["type"] == "json_schema" and fmt["strict"] is True
            props = fmt["schema"]["properties"]
            return answer(json.dumps({k: v["enum"][0] for k, v in props.items()}))
        if first.startswith("Repeat this entire"):
            limit = body["max_output_tokens"]
            line = first.split(": ")[-1]
            limited = limit in (1, 24)
            return answer(
                line[:limit],
                truncated=limited,
                usage={"output_tokens": limit if limited else 40},
            )
        if first.startswith("Return only the reference label supplied"):
            return answer(marker(body.get("instructions", "")))
        if first.startswith("Begin a shipment") and len(items) == 1:
            assert not tools
            return answer("READY")
        if first.startswith("Keep the reference label") and len(items) == 1:
            if body["store"]:
                self.stored["resp_private_test"] = marker(first)
            return answer("READY")
        if last.startswith("Return only the previous reference"):
            if len(items) > 1:
                assert len(items) == 3 and items[1]["id"] == "msg_synthetic"
                assert text(items[1]) == "READY"
                return answer(marker(first))
            return answer(self.stored.get(body.get("previous_response_id"), "NONE"))
        if any(text(i).startswith("Find the parcel") for i in items):
            lookup = body["tools"][0]
            warm = first in self.cache
            self.cache.add(first)
            usage = {
                "input_tokens": 1700,
                "input_tokens_details": {"cached_tokens": 1500 if warm else 0},
            }
            if lookup["type"] == "function":
                return answer(calls=[lookup])
            assert lookup["type"] == "tool_search" and lookup["execution"] == "client"
            if items[-1]["type"] == "function_call_output":
                assert items[-1]["call_id"] == items[-2]["call_id"] == "call_0"
                return answer(json.loads(items[-1]["output"])["code"])
            if items[-1]["type"] == "tool_search_output":
                assert items[-2]["type"] == "tool_search_call"
                assert items[-1]["call_id"] == items[-2]["call_id"] == "search_id"
                return answer(calls=items[-1]["tools"], usage=usage)
            goal = lookup["parameters"]["properties"]["goal"]["enum"][0]
            return httpx.Response(
                200,
                json={
                    "status": "completed",
                    "output": [
                        {
                            "type": "tool_search_call",
                            "execution": "client",
                            "call_id": "search_id",
                            "arguments": {"goal": goal},
                            "status": "completed",
                        }
                    ],
                    "usage": usage,
                },
            )
        if last.startswith("Copy the secret parcel label"):
            # Count padding once at each location where this endpoint renders it.
            result = items[-2]
            parts = [t["description"] for t in tools]
            if result["type"] == "tool_search_output":
                found = result["tools"]
                if self.hoist:
                    parts.extend(t["description"] for t in found)
                if self.echo:
                    parts.append(json.dumps(found))
            else:
                parts.append(result["output"])
            rendered = " ".join(parts)
            return answer(
                marker(rendered),
                usage={"input_tokens": 320 + rendered.count(" spare")},
            )
        if first.startswith("Reference label") and any(
            t["type"] == "tool_search" for t in body.get("tools", [])
        ):
            found = [
                tool
                for i in items
                if i["type"] == "tool_search_output"
                for tool in i["tools"]
            ]
            upfront = tools + found if self.hoist else tools
            key = (first, json.dumps(upfront, sort_keys=True))
            hits = 1499 if key in self.cache else 0
            self.cache.add(key)
            calls = (tools or found) if last.startswith("Call the parcel") else []
            return answer(
                "READY",
                calls=calls,
                usage={
                    "input_tokens": 1650 if calls else 1500,
                    "input_tokens_details": {"cached_tokens": hits},
                },
            )
        if first.startswith("Reference label"):
            hits = 1400 if first in self.cache else 0
            self.cache.add(first)
            value = "READY" if last == "Reply with only READY." else marker(first)
            if last.startswith("Return the reference label followed"):
                value = " ".join([value, *names])
            return answer(
                value,
                usage={
                    "input_tokens": 1500,
                    "input_tokens_details": {"cached_tokens": hits},
                },
            )
        if re.match(r"What is [0-9]+ times ", first):
            a, b = map(int, re.findall("[0-9]+", first))
            config = body.get("reasoning", {})
            mode = "summary" if config.get("summary") == "auto" else "content"
            if config.get("effort") == "none":
                mode = None
            return answer(str(a * b), channel=mode)
        if "warehouse code" in first:
            prev = " ".join(text(i) for i in items[:-1])
            prev += " ".join(p["text"] for i in items for p in i.get("summary", []))
            suffix = " 17" if items[-1]["type"] == "function_call_output" else ""
            return answer(marker(prev) + suffix)
        if first.startswith("List the exact"):
            return answer(",".join(names))
        if first.startswith("Copy the service"):
            return answer(marker(tools[0]["description"]) if tools else "NONE")
        if first.startswith("Copy the required"):
            if not tools:
                return answer("NONE")
            params = tools[0]["parameters"]
            key = params["required"][0]
            return answer(key + " " + params["properties"][key]["enum"][0])
        if (
            first.startswith(("Look up the shipment", "Begin a shipment"))
            and items[-1]["type"] == "function_call_output"
        ):
            assert items[-1]["call_id"] == items[-2]["call_id"] == "call_0"
            return answer(json.loads(items[-1]["output"])["code"])
        if first.startswith("Look up the parcel"):
            assert [i["type"] for i in items] == [
                "message",
                "message",
                "function_call",
                "function_call_output",
            ]
            return answer(
                marker(text(items[1])) + " " + json.loads(items[2]["arguments"])["code"]
            )
        if first.startswith("Get both"):
            values = {
                i["call_id"]: i["output"]
                for i in items
                if i["type"] == "function_call_output"
            }
            return answer(
                " ".join(
                    values[i["call_id"]] for i in items if i["type"] == "function_call"
                )
            )
        if first.startswith("Call the primary"):
            choice = body.get("tool_choice")
            if choice == "none":
                return answer(marker(first))
            if choice:
                assert set(choice) == {"type", "name"} and choice["type"] == "function"
                return answer(calls=[t for t in tools if t["name"] == choice["name"]])
            return answer(calls=tools[:1])
        if (
            first.startswith("Reply only with")
            and body.get("tool_choice") != "required"
        ):
            return answer(marker(first))
        if first.startswith("Search for"):
            result = items[-2]
            if result["type"] == "tool_search_output":
                assert items[1]["type"] == "tool_search_call"
                assert items[1]["call_id"] == result["call_id"]
                assert result["execution"] == "client"
                assert body["tools"][0]["type"] == "tool_search"
                found = result["tools"]
            else:
                found = (
                    json.loads(result["output"])
                    if result["output"].startswith("[")
                    else []
                )
            if last.startswith("Report only"):
                return answer(found[0]["name"] if found else "EMPTY")
            tools = [t for t in tools if t["name"] != "search_tools"] + found
        if first.startswith("Begin a parcel"):
            choices = [t for t in tools if "parcel" in t["description"]]
            return answer(calls=choices or tools[:1])
        if body.get("parallel_tool_calls") is False:
            tools = tools[:1]
        return answer(calls=tools) if tools else answer("NONE")


def run(*names, edit=None, reply=None, cache_namespace=""):
    endpoint = NativeEndpoint()
    bodies = []

    def wire(request):
        assert request.url.path == "/v1/responses"
        assert request.headers["authorization"] == "Bearer synthetic-key"
        body = json.loads(request.content)
        bodies.append(json.loads(request.content))
        if edit:
            edit(body)
        if reply:
            custom = reply(body)
            if custom is not None:
                return custom
        return endpoint(body)

    def open_client(profile):
        return Responses(
            base_url="https://test.invalid",
            model="local",
            api_key="synthetic-key",
            profile=profile,
            transport=httpx.MockTransport(wire),
        )

    results = asyncio.run(
        evaluate(open_client, select(names), seed=711, cache_namespace=cache_namespace)
    )
    return results, bodies


def test_positive_endpoint_supports_the_full_responses_catalog():
    findings, bodies = run()
    assert len(findings) == len(PROBES)
    assert all(f.status == Status.SUPPORTED for f in findings), [
        f for f in findings if f.status != Status.SUPPORTED
    ]
    assert sum(len(a.evidence) for f in findings for a in f.attempts) == len(bodies)
    serialized = json.dumps([asdict(f) for f in findings])
    for private in (
        "synthetic-key",
        "test.invalid",
        "private test trace",
        "resp_private_test",
        "msg_synthetic",
        "call_0",
    ):
        assert private not in serialized


def test_every_responses_probe_has_a_documented_method_and_decision():
    docs = Path(__file__).resolve().parents[1] / "docs" / "evals" / "responses"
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
    ("probe", "key"),
    [
        ("instructions", "instructions"),
        ("response_schema", "text"),
        ("reasoning_summary", "reasoning"),
        ("reasoning_effort", "reasoning"),
        ("tool_names", "tools"),
        ("tool_schema", "tools"),
        ("tool_schema_visibility", "tools"),
        ("tool_choice_required", "tool_choice"),
        ("tool_choice_named", "tool_choice"),
        ("tool_choice_none", "tool_choice"),
        ("parallel_tool_calls", "parallel_tool_calls"),
        ("previous_response_id", "previous_response_id"),
    ],
)
def test_dropped_fields_fail_even_if_every_request_returns_200(probe, key):
    findings, _ = run(probe, edit=lambda body: body.pop(key, None))
    assert findings[-1].status == Status.NOT_OBSERVED


def test_previous_id_sends_only_the_followup_and_a_real_id():
    def reject(body):
        if "previous_response_id" in body:
            return httpx.Response(
                400, json={"error": {"message": "private internal detail"}}
            )

    findings, bodies = run("previous_response_id", reply=reject)
    assert findings[-1].status == Status.REJECTED
    parent, replay, stored, continuation = bodies[1:]
    assert not parent["store"] and not replay["store"] and stored["store"]
    assert parent["input"] == stored["input"]
    assert continuation["input"] == replay["input"][-1:]
    assert continuation["previous_response_id"] == "resp_private_test"
    assert marker(text(parent["input"][0])) not in json.dumps(continuation)
    assert "private internal detail" not in repr(findings)


@pytest.mark.parametrize("context", ["text", "declared", "tool"])
@pytest.mark.parametrize("channel", ["content", "summary"])
def test_replay_requires_a_marker_confined_to_the_selected_reasoning_item(
    context, channel
):
    seen = []

    def strip(body):
        for item in body["input"]:
            if item["type"] != "reasoning":
                continue
            value = marker(json.dumps(item.pop(channel)))
            if value != "UNKNOWN":
                assert value not in json.dumps(body)
                seen.append(value)

    findings, _ = run(f"replay_{context}_{channel}", edit=strip)
    assert len(seen) == 1
    assert findings[-1].status == Status.NOT_OBSERVED


@pytest.mark.parametrize(
    "probe", ["search_call", "search_visibility", "additional_tools"]
)
def test_late_names_cannot_be_guessed_from_ordinary_history(probe):
    def strip(body):
        for item in body["input"]:
            if item["type"] in ("tool_search_output", "additional_tools"):
                tool = item["tools"].pop()
                assert "function" not in tool and tool["name"] not in json.dumps(body)

    findings, _ = run(probe, edit=strip)
    assert findings[-1].status == Status.NOT_OBSERVED


def test_summary_channel_does_not_pass_as_plain_content():
    def both(body):
        if body.get("reasoning", {}).get("summary") == "auto":
            res = NativeEndpoint()(body).json()
            res["output"][0]["content"] = [
                {"type": "reasoning_text", "text": "unrequested"}
            ]
            return httpx.Response(200, json=res)

    findings, _ = run("reasoning_summary", reply=both)
    assert findings[-1].status == Status.NOT_OBSERVED


def test_response_schema_call_pairs_hold_hidden_declaration_constant():
    results, bodies = run("tool_schema_visibility", "tool_schema", "tool_schema_none")
    _, read, ordinary, none = bodies
    assert read["tools"] == ordinary["tools"] == none["tools"]
    assert ordinary["input"] == none["input"]
    assert none["reasoning"] == {"effort": "none"} and "reasoning" not in ordinary
    assert len(results) == 4


def test_cli_uses_the_selected_transport_and_sanitizes_reports(
    tmp_path, monkeypatch, capsys
):
    import importlib
    import runpy
    import sys

    from llk_stack.llm_client.backends import responses

    examples = Path(__file__).resolve().parents[1] / "examples"
    monkeypatch.syspath_prepend(str(examples))
    monkeypatch.setattr(
        importlib.import_module("_connection"),
        "connection",
        lambda name: {
            "BASE_URL": f"https://{name}.invalid/v1",
            "API_KEY": "secret-key",
            "MODEL_ID": "demo",
        },
    )
    servers = {name: NativeEndpoint() for name in ("proxy", "direct")}
    sent = []

    def wire(request):
        assert request.url.path == "/v1/responses"
        assert request.headers["authorization"] == "Bearer secret-key"
        route = request.url.host.split(".")[0]
        body = json.loads(request.content)
        sent.append((route, body))
        assert body["temperature"] == 0
        if route == "proxy":
            body.pop("instructions", None)
        return servers[route](body)

    def client(**kwargs):
        return Responses(**kwargs, transport=httpx.MockTransport(wire))

    monkeypatch.setattr(responses, "Responses", client)
    path = examples / "probe.py"
    markdown = tmp_path / "test.md"
    report = tmp_path / "test.json"
    args = [
        str(path),
        "--transport",
        "responses",
        "--connection",
        "proxy",
        "direct",
        "--seed",
        "447",
        "--temperature",
        "0",
        "--only",
        "instructions",
        "reasoning_summary",
        "previous_response_id",
        "late_system_user_cache",
        "search_hoist_cache",
        "search_schema_copies",
        "--json",
        str(report),
        "--markdown",
        str(markdown),
    ]
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(path), run_name="__main__")
    assert exit_info.value.code == 0
    data = json.loads(report.read_text())
    assert data["transport"] == "responses"
    assert len(sent) == 68
    assert data["targets"]["proxy"]["findings"][1]["status"] == "not_observed"
    assert data["targets"]["direct"]["findings"][1]["status"] == "supported"
    output = capsys.readouterr().out
    assert "proxy=not_observed" in output
    md = markdown.read_text()
    assert "# Responses capability comparison" in md
    assert "reasoning.summary" in md
    assert "docs/evals/responses/previous_response_id.md" in md
    assert "| 1 | user-system | 0/1500 → 1499/1500 |" in md
    assert "| 1 | match | 0/1500 → 1499/1650 |" in md
    assert "| 1 | decoy | 0/1500 → 0/1650 |" in md
    assert "| 1 | search | —/320 → —/832 (+512) |" in md
    assert "search matched the two-copy control" in output
    for private in (
        "private test trace",
        "resp_private_test",
        "secret-key",
        "msg_synthetic",
        ".invalid",
        "Reply with exactly",
    ):
        assert private not in md + report.read_text() + output


def test_transport_catalog_rejects_wrong_probe_names_before_reading_env(
    monkeypatch, capsys
):
    import importlib
    import runpy
    import sys

    examples = Path(__file__).resolve().parents[1] / "examples"
    monkeypatch.syspath_prepend(str(examples))
    monkeypatch.setattr(
        importlib.import_module("_connection"),
        "connection",
        lambda _: pytest.fail("unexpected connection read"),
    )
    path = examples / "probe.py"
    for transport, wrong in (
        ("responses", "stop_sequence"),
        ("chat_completion", "previous_response_id"),
    ):
        monkeypatch.setattr(
            sys, "argv", [str(path), "--transport", transport, "--only", wrong]
        )
        with pytest.raises(SystemExit) as exc:
            runpy.run_path(str(path), run_name="__main__")
        assert exc.value.code == 2 and wrong in capsys.readouterr().err
    monkeypatch.setattr(sys, "argv", [str(path), "--transport", "responses", "--list"])
    runpy.run_path(str(path), run_name="__main__")
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[0] for line in lines] == [p.name for p in PROBES]


@pytest.mark.parametrize("context", ["text", "declared", "tool"])
def test_replay_variants_differ_only_by_the_empty_summary(context):
    def drop(body):
        for item in body["input"]:
            if item["type"] == "reasoning" and item.get("summary") == []:
                item.pop("content", None)

    (_, full, without), _ = run(
        f"replay_{context}_content", f"replay_{context}_content_only", edit=drop
    )
    assert full.status == Status.NOT_OBSERVED and without.status == Status.SUPPORTED
    _, bodies = run(f"replay_{context}_content", f"replay_{context}_content_only")
    for original, filtered in zip(bodies[1:4], bodies[4:], strict=True):
        for item in original["input"]:
            if item["type"] == "reasoning":
                assert item.pop("summary") == []
        assert original == filtered


def test_repeated_search_is_a_miss_even_when_a_real_call_exists():
    def reply(body):
        if any(i["type"] == "tool_search_output" for i in body["input"]):
            return httpx.Response(
                200,
                json={
                    "status": "completed",
                    "output": [
                        {
                            "type": "tool_search_call",
                            "execution": "client",
                            "call_id": "again",
                            "arguments": {"query": "again"},
                        }
                    ],
                },
            )

    results, _ = run("search_call", reply=reply)
    target = results[-1]
    assert target.status == Status.NOT_OBSERVED
    assert target.attempts[0].evidence[-1].calls == 1


def test_inline_tool_cache_keeps_the_initial_list_and_requires_both_names():
    results, bodies = run("inline_tool_cache")
    assert results[-1].status == Status.SUPPORTED
    parent, branch = bodies[-2:]
    assert parent["tools"] == branch["tools"] and len(parent["tools"]) == 1
    assert branch["input"][-2]["type"] == "additional_tools"
    assert branch["input"][:-3] == parent["input"]

    def remove(body):
        body["input"] = [
            item for item in body["input"] if item["type"] != "additional_tools"
        ]

    lost, _ = run("inline_tool_cache", edit=remove)
    assert lost[-1].status == Status.INCONCLUSIVE


def test_first_late_tool_cache_has_no_request_wide_definitions():
    results, bodies = run("first_tool_cache")
    assert results[-1].status == Status.SUPPORTED
    parent, branch = bodies[-2:]
    assert "tools" not in parent and "tools" not in branch
    assert branch["input"][:-3] == parent["input"]
    assert branch["input"][-2]["type"] == "additional_tools"


def test_mixed_late_declarations_can_fail_independently_of_first_tool():
    def drop_when_upfront_present(body):
        if body.get("tools"):
            body["input"] = [
                i for i in body["input"] if i["type"] != "additional_tools"
            ]

    findings, bodies = run("additional_tools_mixed", edit=drop_when_upfront_present)
    _, both, late, mixed = bodies
    assert late["input"] == mixed["input"] and "tools" not in late
    assert both["tools"] == mixed["tools"] + mixed["input"][-2]["tools"]
    assert findings[-1].status == Status.NOT_OBSERVED
    assert findings[-1].attempts[0].evidence[-1].calls == 1


def test_search_must_be_a_native_call_even_if_the_arguments_match():
    def substitute(body):
        for tool in body.get("tools", []):
            if tool["type"] == "tool_search":
                tool.update(type="function", name="search_tools")

    findings, _ = run("search_initiate", "search_result", edit=substitute)
    assert findings[-2].status == Status.NOT_OBSERVED
    assert findings[-1].status == Status.INCONCLUSIVE


def test_real_search_checks_both_links_and_never_leaks_the_answer_into_the_prompt():
    results, bodies = run("search_result")
    assert results[-1].status == Status.SUPPORTED
    _, request, found, followup = bodies
    assert request["tools"] == found["tools"] == followup["tools"]
    item = found["input"][-1]
    assert item["type"] == "tool_search_output"
    assert item["tools"][0]["name"] not in json.dumps(request)
    assert followup["input"][:-2] == found["input"]
    reply = followup["input"][-1]
    assert reply["type"] == "function_call_output"
    assert json.loads(reply["output"])["code"] not in json.dumps(found)

    def drop_code(body):
        if body["input"][-1]["type"] == "function_call_output":
            body["input"][-1]["output"] = '{"code":"NONE"}'

    lost, _ = run("search_result", edit=drop_code)
    assert lost[-1].status == Status.NOT_OBSERVED


def test_search_cache_needs_a_valid_discovered_call_and_cache_gain():
    def lose_function(body):
        if body["input"][-1]["type"] == "tool_search_output":
            body["input"][-1]["tools"] = []

    lost, _ = run("search_cache", edit=lose_function)
    assert lost[-1].status == Status.INCONCLUSIVE

    def no_cache(body):
        if body["input"][-1]["type"] == "tool_search_output":
            return NativeEndpoint()(body)

    uncached, _ = run("search_cache", reply=no_cache)
    assert uncached[-1].status == Status.NOT_OBSERVED


@pytest.mark.parametrize(
    "hoist, echo, prefix, copies",
    [
        (True, True, Status.SUPPORTED, Status.SUPPORTED),
        (True, False, Status.SUPPORTED, Status.NOT_OBSERVED),
        (False, True, Status.NOT_OBSERVED, Status.NOT_OBSERVED),
    ],
)
def test_search_placement_distinguishes_visibility_from_location(
    hoist, echo, prefix, copies
):
    (_, location, cost), _ = run(
        "search_hoist_cache",
        "search_schema_copies",
        reply=NativeEndpoint(hoist=hoist, echo=echo),
    )
    assert (location.status, cost.status) == (prefix, copies)


def test_description_cost_uses_one_lookup_per_route():
    def lookup_names(route):
        _, requests = run("search_schema_copies", cache_namespace=route)
        assert len(requests) == 9
        names = {r["tools"][-1]["name"] for r in requests[1::4]}
        (name,) = names
        assert all(name in json.dumps(r) for r in requests[1:])
        return name

    assert lookup_names("direct") != lookup_names("gateway")


def test_search_priming_uses_independent_prefixes_and_a_same_name_decoy():
    _, bodies = run("search_hoist_cache")
    primes, follows = bodies[1::2], bodies[2::2]
    assert len(primes) == len(follows) == 5
    assert len({marker(text(p["input"][0])) for p in primes}) == 5
    for prime, follow in zip(primes, follows, strict=True):
        assert follow["input"][:3] == prime["input"]
        assert text(follow["input"][3]) == "READY"
        assert all(i["type"] == "message" for i in prime["input"])
    assert primes[0]["tools"] == follows[0]["tools"] == follows[1]["tools"]
    assert primes[1]["tools"] == primes[3]["tools"]
    assert len(primes[2]["tools"]) == 1
    for follow in follows[2:]:
        assert follow["tools"] == primes[2]["tools"]
        result = follow["input"].pop(-2)
        assert result["type"] == "tool_search_output"
        (f,) = result["tools"]
        assert f["name"] not in json.dumps(follow)
        assert f == primes[4]["tools"][1]
        assert {**f, "description": primes[3]["tools"][1]["description"]} == primes[3][
            "tools"
        ][1]
        assert f != primes[3]["tools"][1]


@pytest.mark.parametrize(
    "kind", ["cold", "warm", "wrong", "missing", "partial", "contaminated"]
)
def test_indiscriminate_or_ambiguous_reuse_cannot_prove_hoisting(kind):
    endpoint = NativeEndpoint()

    def change(body):
        data = endpoint(body).json()
        usage = data.get("usage")
        if usage:
            target = any(i["type"] == "tool_search_output" for i in body["input"])
            follow = len(body["input"]) > 3
            if kind == "missing":
                usage.pop("input_tokens_details")
            elif kind == "contaminated" and not follow:
                usage["input_tokens_details"]["cached_tokens"] = 1350
            elif follow and (target or kind in ("cold", "warm")):
                usage["input_tokens_details"]["cached_tokens"] = {
                    "cold": 0,
                    "warm": 1499,
                    "wrong": 0,
                    "partial": 800,
                    "contaminated": 1499,
                }[kind]
        return httpx.Response(200, json=data)

    findings, _ = run("search_hoist_cache", reply=change)
    assert findings[-1].status == Status.INCONCLUSIVE


@pytest.mark.parametrize("probe", ["search_hoist_cache", "search_schema_copies"])
def test_lost_search_declaration_cannot_establish_placement(probe):
    def drop(body):
        for item in body["input"]:
            if item["type"] == "tool_search_output":
                item["tools"] = []

    findings, _ = run(probe, edit=drop)
    assert findings[-1].status == Status.INCONCLUSIVE


@pytest.mark.parametrize(
    "name,status",
    [
        ("late_system", Status.NOT_OBSERVED),
        ("search_schema_copies", Status.INCONCLUSIVE),
    ],
)
def test_extra_words_are_diagnosed_without_passing_or_disclosing_the_label(
    name, status
):
    def verbose(body):
        if len(body["input"]) > 1:
            code = marker(json.dumps(body))
            assert code != "UNKNOWN"
            return answer("The answer is " + code)

    findings, bodies = run(name, reply=verbose)
    assert findings[-1].status == status
    assert "all markers in text" in findings[-1].attempts[0].detail
    assert marker(json.dumps(bodies[-1])) not in repr(findings)


@pytest.mark.parametrize("kind", ["no_usage", "inconsistent", "ambiguous", "constant"])
def test_schema_copy_counts_require_calibration(kind):
    endpoint = NativeEndpoint()

    def change(body):
        data = endpoint(body).json()
        if data.get("usage"):
            result = body["input"][-2]
            if kind == "no_usage":
                data.pop("usage")
            elif kind == "constant":
                data["usage"]["input_tokens"] = 500
            elif (
                kind == "inconsistent"
                and result["type"] == "function_call_output"
                and len(body["tools"]) == 2
                and " spare" in result["output"]
            ):
                data["usage"]["input_tokens"] -= 100
            elif (
                kind == "ambiguous"
                and result["type"] == "tool_search_output"
                and " spare" in json.dumps(result)
            ):
                data["usage"]["input_tokens"] -= 130
        return httpx.Response(200, json=data)

    findings, _ = run("search_schema_copies", reply=change)
    assert findings[-1].status == Status.INCONCLUSIVE


@pytest.mark.parametrize("demote", [True, False])
def test_late_system_and_user_need_bidirectional_cache_equivalence(demote):
    (_, verdict), bodies = run(
        "late_system_user_cache", reply=NativeEndpoint(demote=demote)
    )
    assert verdict.status == (Status.SUPPORTED if demote else Status.NOT_OBSERVED)
    _, stable, repeat, change, edited, user, system, other_system, other_user = bodies
    assert stable == repeat and change != edited
    for src, dst in [(user, system), (other_user, other_system)]:
        assert src["input"][-2]["role"] == "user"
        assert dst["input"][-2]["role"] == "system"
        src["input"][-2]["role"] = "system"
        assert src == dst


def test_asymmetric_role_reuse_is_inconclusive():
    endpoint = NativeEndpoint()

    def one_direction(body):
        data = endpoint(body).json()
        if len(body["input"]) > 2 and body["input"][-2]["role"] == "system":
            data["usage"]["input_tokens_details"]["cached_tokens"] = 0
        return httpx.Response(200, json=data)

    findings, _ = run("late_system_user_cache", reply=one_direction)
    assert findings[-1].status == Status.INCONCLUSIVE


@pytest.mark.parametrize("misses", [{1}, {2}, {1, 2}])
def test_first_tool_needs_either_cache_control(misses):
    endpoint = NativeEndpoint()
    calls = 0

    def server(body):
        nonlocal calls
        calls += 1
        if calls in {2 * i + 1 for i in misses}:
            return answer("wrong label")
        return endpoint(body)

    findings, requests = run("first_tool_cache", reply=server)
    assert [f.probe for f in findings] == [
        "text",
        "prefix_cache",
        "continuation_cache",
        "first_tool_cache",
    ]
    if len(misses) == 2:
        assert findings[-1].status == Status.SKIPPED
        assert len(requests) == 5
    else:
        assert findings[-1].status == Status.SUPPORTED
        assert len(requests) == 7
