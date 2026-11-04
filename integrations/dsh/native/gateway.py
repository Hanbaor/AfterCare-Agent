"""Local DSH inference adapter. All upstream calls use the shared PostgreSQL budget."""

import json
import os
import secrets
import time
from uuid import uuid4
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import StreamingResponse
from aftercare.agent import completion, model_task

app = FastAPI()
attempts = 0


@app.post("/v1/chat/completions")
async def generate(request: Request):
    global attempts
    if not secrets.compare_digest(
        request.headers.get("authorization", ""),
        "Bearer " + os.environ["DSH_GATE_TOKEN"],
    ):
        raise HTTPException(403)
    if attempts >= 12:
        raise HTTPException(429, "DSH verification attempt bound reached")
    body = await request.json()
    allowed = [
        t
        for t in body.get("tools", [])
        if t.get("function", {}).get("name", "").startswith("mcp__aftercare__")
    ]
    if not allowed:
        raise HTTPException(422, "No AfterCare MCP tools discovered in DSH profile")
    attempts += 1
    model_task.set("dsh-native-verify")
    answer = await completion(body["messages"], allowed)
    calls = answer.get("tool_calls", [])
    if any(
        c["function"]["name"] not in {t["function"]["name"] for t in allowed}
        for c in calls
    ):
        raise HTTPException(400, "Out-of-scope function")
    delta = {"role": "assistant"}
    if calls:
        delta["tool_calls"] = [{**call, "index": i} for i, call in enumerate(calls)]
    else:
        delta["content"] = answer.get("content") or ""
    base = {
        "id": "chatcmpl-" + uuid4().hex,
        "model": body["model"],
        "created": int(time.time()),
        "object": "chat.completion.chunk",
    }

    async def stream():
        for d, finish in [(delta, None), ({}, "tool_calls" if calls else "stop")]:
            yield (
                "data: "
                + json.dumps(
                    {
                        **base,
                        "choices": [{"index": 0, "delta": d, "finish_reason": finish}],
                    },
                    ensure_ascii=False,
                )
                + "\n\n"
            )
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
