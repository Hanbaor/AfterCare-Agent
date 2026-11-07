"""Bounded real-provider development dialogue; never a frozen-set score."""

import asyncio
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from uuid import uuid4

import httpx

from aftercare import agent
from aftercare.config import ROOT, required
from aftercare.db import db, emit, scope
from aftercare.failures import describe

import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--expect-model", required=True)
args = parser.parse_args()
if required("LLM_MODEL") != args.expect_model:
    raise SystemExit("Configured model differs from --expect-model; no requests sent")

ORIGIN = "http://localhost:8780"
out = ROOT / "artifacts/model-context"
out.mkdir(parents=True, exist_ok=True)
run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
report = {
    "model": required("LLM_MODEL"),
    "type": "real-model development dialogue; not holdout or baseline",
    "run": run_id,
    "turns": [],
    "status": "running",
    "base_commit": subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True
    ).strip(),
    "runtime_source_sha256": {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        for name in ("aftercare/agent.py", "aftercare/model_context.py")
    },
}
original = agent.completion
calls = 0


async def bounded(*args, **kwargs):
    global calls
    if calls >= 12:
        raise ValueError("本次开发核验已达到12次模型调用上限")
    calls += 1
    return await original(*args, **kwargs)


agent.completion = bounded
with (
    httpx.Client(base_url=ORIGIN, timeout=30, trust_env=False) as customer,
    httpx.Client(base_url=ORIGIN, timeout=30, trust_env=False) as operator,
):
    customer.post(
        "/api/shopping/experience", headers={"Origin": ORIGIN}, json={}
    ).raise_for_status()
    me = customer.get("/api/me").raise_for_status().json()
    customer.headers["X-CSRF"] = me["csrf"]
    owner = me["owner"]
    credentials = json.loads((ROOT / ".runtime/accounts.json").read_text())
    operator.post(
        "/api/login",
        json={"name": "operator", "password": credentials["operator"], "shop": "mall"},
    ).raise_for_status()
    operator.headers["X-CSRF"] = operator.get("/api/me").json()["csrf"]
    tickets = []
    for category, description in (
        ("REPAIR", "耳机左侧没有声音，已尝试重新连接"),
        ("REPAIR", "台灯充不上电，想咨询检修方式"),
        ("INVOICE", "请核实上次订单的开票抬头"),
    ):
        tickets.append(
            customer.post(
                "/api/tickets", json={"category": category, "description": description}
            )
            .raise_for_status()
            .json()
        )
    target = tickets[0]
    operator.post(
        "/api/ops/ticket/" + target["ticket_ref"],
        json={
            "version": target["version"],
            "status": "IN_PROGRESS",
            "note": "QA 真实模型开发对话",
            "response": "请先用另一台设备复测耳机左声道；仍无声请补充购买时间和问题视频。当前尚未确认维修费用。",
            "message_id": str(uuid4()),
        },
    ).raise_for_status()
    chat = uuid4()
    s = scope(owner, "mall")
    with db() as c:
        c.execute(
            "INSERT INTO chat(id,owner,shop,title,external_driver) VALUES(%s,%s,'mall','QA real service dialogue',true)",
            (chat, owner),
        )
    report.update(
        chat=str(chat), owner=owner, fixture_tickets=[t["ticket_ref"] for t in tickets]
    )
    try:
        for text, expected in (
            ("之前反馈的耳机左边没声音，你们后来给我答复了吗？", tickets[0]),
            ("你们是不是已经免费给我修好了？", tickets[0]),
            ("那台灯充电的问题，你们发给我的处理建议是哪一条？", tickets[1]),
        ):
            job = {
                "id": uuid4(),
                "chat": chat,
                "owner": owner,
                "shop": "mall",
                "input": text,
            }
            # External driver owns execution; no READY work can reach the live worker.
            with db() as c:
                c.execute(
                    "INSERT INTO job(id,chat,input,state) VALUES(%s,%s,%s,'DONE')",
                    (job["id"], chat, text),
                )
                emit(c, s, "user", {"message": text}, chat)
            try:
                reply = asyncio.run(agent.run(job))
                error = None
            except Exception as exc:
                reply, error = "", describe(exc, job)
            with db() as c:
                emit(
                    c,
                    s,
                    "assistant",
                    {
                        "message": reply,
                        "status": "FAILED" if error else "DONE",
                        "job_id": str(job["id"]),
                    },
                    chat,
                )
                events = c.execute(
                    "SELECT kind,body FROM event WHERE chat=%s AND body->>'job_id'=%s ORDER BY id",
                    (chat, str(job["id"])),
                ).fetchall()
            results = [e["body"] for e in events if e["kind"] == "tool"]
            reads = [
                e
                for e in results
                if e["name"] == "get_service_request"
                and e["result"].get("ok")
                and e["result"]["data"]["ticket_ref"] == expected["ticket_ref"]
            ]
            report["turns"].append(
                {
                    "input": text,
                    "reply": reply,
                    "error": error,
                    "correct_ticket_read": bool(reads),
                    "events": events,
                }
            )
            if error:
                break
        with db() as c:
            usage = c.execute(
                "SELECT outcome,count(*) attempts,sum(tokens) tokens FROM usage_attempt WHERE task=%s GROUP BY outcome",
                (str(chat),),
            ).fetchall()
            counts = c.execute(
                "SELECT (SELECT count(*) FROM action WHERE owner=%s) actions,(SELECT count(*) FROM ticket WHERE owner=%s) tickets",
                (owner, owner),
            ).fetchone()
        report.update(usage=usage, writes=counts)
        report["status"] = (
            "passed"
            if len(report["turns"]) == 3
            and all(
                r["correct_ticket_read"] and not r["error"] for r in report["turns"]
            )
            and counts["actions"] == 0
            and counts["tickets"] == 3
            else "failed"
        )
    finally:
        report["model_attempts_in_driver"] = calls
        path = out / ("service-probe-" + run_id + ".json")
        path.write_text(json.dumps(report, ensure_ascii=False, default=str, indent=2))
        print(
            json.dumps(
                {
                    "path": str(path),
                    "status": report["status"],
                    "calls": calls,
                    "turns": [
                        {k: v for k, v in t.items() if k != "events"}
                        for t in report["turns"]
                    ],
                },
                ensure_ascii=False,
            )
        )
