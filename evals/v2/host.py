"""One real host process per user turn. Fault hooks exist only in this evaluation executable."""

import asyncio
import json
import os
from pathlib import Path
import sys
from mcp import Client
from aftercare import agent
from aftercare.client import client, endpoint
from aftercare.db import db, emit, scope
from aftercare.failures import describe

request = Path(sys.argv[1])
payload = json.loads(request.read_text())
job = payload["job"]
output = Path(payload["output"])
history_path = Path(payload["history"])
marker = Path(payload["fault_marker"])
endpoint.set(payload["mcp_endpoint"])
original_completion = agent.completion


def fault_event(kind, **facts):
    with marker.open("a") as f:
        f.write(json.dumps({"kind": kind, "host_pid": os.getpid(), **facts}) + "\n")
        f.flush()
        os.fsync(f.fileno())


async def bounded_completion(*args, **kwargs):
    with db() as c:
        used = c.execute(
            "SELECT count(*) attempts,coalesce(sum(tokens),0) tokens FROM usage_attempt WHERE task=ANY(%s)",
            (payload["case_chats"],),
        ).fetchone()
    if payload.get("fault") == "provider_budget_after_one" and used["attempts"] >= 1:
        fault_event("injected_task_budget")
        raise ValueError("本次评测注入：模型预算已用尽")
    if used["attempts"] >= 12 or used["tokens"] >= 90000:
        raise ValueError("本任务模型预算已耗尽")
    return await original_completion(*args, **kwargs)


agent.completion = bounded_completion

if payload.get("fault") in {
    "host_after_receipt",
    "after_java_commit_drop_response",
    "restart_before_send",
}:
    original_call = Client.call_tool

    async def after_receipt(self, name, *args, **kwargs):
        result = await original_call(self, name, *args, **kwargs)
        value = result.structured_content or {}
        state = (value.get("data") or {}).get("state")
        if (
            name == "commit_return_application"
            and value.get("ok")
            and not marker.exists()
        ):
            if payload["fault"] == "host_after_receipt" and state == "SUCCEEDED":
                fault_event(
                    "terminated_after_success_before_checkpoint",
                    application=value["data"]["application"],
                )
                os._exit(71)
            if payload["fault"] in {
                "after_java_commit_drop_response",
                "restart_before_send",
            } and state in {"UNKNOWN", "SUBMITTING"}:
                fault_event("terminated_with_unknown_result", state=state)
                os._exit(72)
        return result

    Client.call_tool = after_receipt


async def baseline():
    """Ordinary complete message history; no full-Agent state, routing or recovery nodes."""
    history = json.loads(history_path.read_text()) if history_path.exists() else []
    history.append({"role": "user", "content": job["input"]})
    agent.model_task.set(str(job["chat"]))
    s = scope(job["owner"], "mall")
    async with client(s.owner, s.shop) as sdk:
        schemas = [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.input_schema,
                },
            }
            for t in (await sdk.list_tools()).tools
        ]
        count = 0
        for _ in range(8):
            msg = await agent.completion(
                [{"role": "system", "content": agent.system_context(job)}, *history],
                schemas,
            )
            history.append(
                {k: msg[k] for k in ("role", "content", "tool_calls") if k in msg}
            )
            if not msg.get("tool_calls"):
                history_path.write_text(json.dumps(history, ensure_ascii=False))
                return msg.get("content") or ""
            for tool in msg["tool_calls"]:
                count += 1
                if count > 16:
                    raise ValueError("任务工具预算已耗尽")
                name = tool["function"]["name"]
                result = await sdk.call_tool(
                    name, json.loads(tool["function"]["arguments"])
                )
                value = result.structured_content or {"ok": False}
                with db() as c:
                    emit(
                        c,
                        s,
                        "tool",
                        {"name": name, "job_id": str(job["id"]), "result": value},
                        job["chat"],
                    )
                history.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool["id"],
                        "content": json.dumps(value, ensure_ascii=False),
                    }
                )
            # Save complete tool exchanges only. On a crash, the unfinished operation
            # is rechecked through the same ledger tools, never inferred as approved.
            history_path.write_text(json.dumps(history, ensure_ascii=False))
    raise ValueError("任务模型预算已耗尽")


async def main():
    try:
        if payload["variant"] == "mcp_probe":
            async with client(job["owner"], "mall") as sdk:
                r = await sdk.call_tool(
                    "commit_return_application", {"action_ref": payload["probe_action"]}
                )
                result = {
                    "status": "completed",
                    "receipt": r.structured_content,
                    "host_pid": os.getpid(),
                }
                output.write_text(json.dumps(result, ensure_ascii=False, indent=2))
                return
        reply = await asyncio.wait_for(
            agent.run(job) if payload["variant"] == "full" else baseline(), 180
        )
        result = {"status": "completed", "reply": reply}
    except Exception as exc:
        failure = describe(exc, job)
        result = {
            "status": "failed",
            "failure": failure,
            "reply": failure["message"],
            "exception": type(exc).__name__,
        }
    result["host_pid"] = os.getpid()
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2))


asyncio.run(main())
