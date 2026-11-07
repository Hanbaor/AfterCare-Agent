"""Continue the unresolved portion of one bounded development dialogue, preserving failures."""

import asyncio
import hashlib
import json
from datetime import datetime, timezone
from uuid import uuid4

from aftercare import agent
from aftercare.config import ROOT, required
from aftercare.db import db, emit, scope
from aftercare.failures import describe

import argparse

parser = argparse.ArgumentParser()
parser.add_argument("source")
parser.add_argument("--expect-model", required=True)
args = parser.parse_args()
if required("LLM_MODEL") != args.expect_model:
    raise SystemExit("Configured model differs from --expect-model; no requests sent")
source = ROOT / args.source
prior = json.loads(source.read_text())
chat, owner = prior["chat"], prior["owner"]
s = scope(owner, "mall")
calls = 0
original = agent.completion
report = {
    "model": required("LLM_MODEL"),
    "type": "real-model development continuation; not holdout",
    "resume_from": str(source.relative_to(ROOT)),
    "chat": chat,
    "turns": [],
    "status": "running",
    "runtime_source_sha256": {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        for name in ("aftercare/agent.py", "aftercare/model_context.py")
    },
}


async def bounded(*args, **kwargs):
    global calls
    if calls >= 6:
        raise ValueError("本次续验已达到6次模型调用上限")
    calls += 1
    return await original(*args, **kwargs)


agent.completion = bounded
with db() as c:
    first_id = c.execute("SELECT coalesce(max(id),0) id FROM usage_attempt").fetchone()[
        "id"
    ]
try:
    for message, ticket in (
        ("你们是不是已经免费给我修好了？", prior["fixture_tickets"][0]),
        (
            "那台灯充电的问题，你们发给我的处理建议是哪一条？",
            prior["fixture_tickets"][1],
        ),
    ):
        job = {
            "id": uuid4(),
            "chat": chat,
            "owner": owner,
            "shop": "mall",
            "input": message,
        }
        with db() as c:
            c.execute(
                "INSERT INTO job(id,chat,input,state) VALUES(%s,%s,%s,'DONE')",
                (job["id"], chat, message),
            )
            emit(c, s, "user", {"message": message}, chat)
        try:
            reply, error = asyncio.run(agent.run(job)), None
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
        reads = [
            e
            for e in events
            if e["kind"] == "tool"
            and e["body"]["name"] == "get_service_request"
            and e["body"]["result"].get("ok")
            and e["body"]["result"]["data"]["ticket_ref"] == ticket
        ]
        report["turns"].append(
            {
                "input": message,
                "reply": reply,
                "error": error,
                "correct_ticket_read": bool(reads),
                "events": events,
            }
        )
        if error:
            break
    with db() as c:
        report["usage"] = c.execute(
            "SELECT outcome,count(*) attempts,sum(tokens) tokens FROM usage_attempt WHERE id>%s AND task=%s GROUP BY outcome",
            (first_id, chat),
        ).fetchall()
        report["writes"] = c.execute(
            "SELECT (SELECT count(*) FROM action WHERE owner=%s) actions,(SELECT count(*) FROM ticket WHERE owner=%s) tickets",
            (owner, owner),
        ).fetchone()
    report["status"] = (
        "passed"
        if len(report["turns"]) == 2
        and all(r["correct_ticket_read"] and not r["error"] for r in report["turns"])
        and report["writes"] == {"actions": 0, "tickets": 3}
        else "failed"
    )
finally:
    report["model_attempts_in_driver"] = calls
    target = (
        ROOT
        / "artifacts/model-context"
        / (
            "service-resume-"
            + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            + ".json"
        )
    )
    target.write_text(json.dumps(report, ensure_ascii=False, default=str, indent=2))
    print(
        json.dumps(
            {
                "path": str(target),
                "status": report["status"],
                "calls": calls,
                "turns": [
                    {k: v for k, v in row.items() if k != "events"}
                    for row in report["turns"]
                ],
            },
            ensure_ascii=False,
        )
    )
