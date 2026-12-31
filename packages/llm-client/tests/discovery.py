"""Synthetic tool discovery endpoint driven by visible request fields."""

import json
import re

import httpx


def discovery(body, cache):
    responses = "input" in body
    history = body["input" if responses else "messages"]
    prompt = json.dumps(history)
    read = "copy the access token" in prompt
    if not read and "discover the parcel lookup" not in prompt:
        return None
    functions = [t.get("function", t) for t in body["tools"]]
    last = history[-1]
    output = (
        last.get("output")
        if responses
        else last.get("content")
        if last.get("role") == "tool"
        else None
    )
    final = last.get("call_id" if responses else "tool_call_id", "").startswith(
        "lookup_"
    )
    read = read and output is not None
    if output and output.startswith("["):
        functions.extend(json.loads(output))
    lookup = next((f for f in functions if f["name"].startswith("lookup_")), None)
    token = "NONE"
    args = {}
    if lookup:
        match = re.search(r"access token is (\w+)", lookup["description"])
        assert match
        token = match[1]
        for key in lookup["parameters"]["required"]:
            args[key] = {"count": 7, "active": True, "code": "007"}.get(key, token)
    if final:
        read = True
        token = output
    name = lookup["name"] if lookup else "search_tools"
    prefix = json.dumps(history[0])
    cached = 1400 if cache is not None and prefix in cache else 0
    if cache is not None:
        cache.add(prefix)
    call = {"name": name, "arguments": json.dumps(args)}
    if responses:
        item = (
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": token}],
            }
            if read
            else {"type": "function_call", "call_id": name, **call}
        )
        return httpx.Response(
            200,
            json={
                "object": "response",
                "id": "resp",
                "status": "completed",
                "output": [item],
                "usage": {
                    "input_tokens": 1500,
                    "input_tokens_details": {"cached_tokens": cached},
                },
            },
        )
    message = {"role": "assistant", "content": token if read else None}
    if not read:
        message["tool_calls"] = [{"type": "function", "id": name, "function": call}]
    return httpx.Response(
        200,
        json={
            "choices": [
                {"finish_reason": "stop" if read else "tool_calls", "message": message}
            ],
            "usage": {
                "prompt_tokens": 1500,
                "prompt_tokens_details": {"cached_tokens": cached},
            },
        },
    )
