"""Actual MCP service reads/writes with a scripted model choice; no provider calls."""

import asyncio
import json
from uuid import uuid4
from aftercare import agent
from aftercare.config import ROOT
from aftercare.db import db, emit, scope

recorded = json.loads(
    (ROOT / "artifacts/model-context/service-probe-20261107T154628Z.json").read_text()
)
owner, lamp = recorded["owner"], recorded["fixture_tickets"][1]
chat = uuid4()
s = scope(owner, "mall")
with db() as c:
    c.execute(
        "INSERT INTO chat(id,owner,shop,title,external_driver) VALUES(%s,%s,'mall','QA service context',true)",
        (chat, owner),
    )
calls = 0
sequence = [
    {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "lamp-read",
                "type": "function",
                "function": {
                    "name": "get_service_request",
                    "arguments": json.dumps({"ticket_ref": lamp}),
                },
            }
        ],
    },
    {"role": "assistant", "content": "耳机已经修好了。"},
]


async def scripted(*args, **kwargs):
    global calls
    calls += 1
    assert sequence, "Unexpected model decision in an explicit service selection"
    return sequence.pop(0)


agent.completion = scripted
turns = []


async def turn(text, hint=None):
    job = {
        "id": uuid4(),
        "chat": chat,
        "owner": owner,
        "shop": "mall",
        "input": text,
        "customer_intent": hint,
    }
    with db() as c:
        c.execute(
            "INSERT INTO job(id,chat,input,state) VALUES(%s,%s,%s,'DONE')",
            (job["id"], chat, text),
        )
        emit(c, s, "user", {"message": text}, chat)
    reply = await agent.run(job)
    with db() as c:
        emit(c, s, "assistant", {"message": reply, "job_id": str(job["id"])}, chat)
        events = c.execute(
            "SELECT body FROM event WHERE chat=%s AND kind='tool' AND body->>'job_id'=%s ORDER BY id",
            (chat, str(job["id"])),
        ).fetchall()
    rows = [e["body"] for e in events]
    assert all(r["result"].get("ok") for r in rows)
    turns.append({"input": text, "reply": reply, "tools": rows})
    return reply, rows


async def main():
    _, rows = await turn("帮我登记新的耳机维修咨询，右侧偶尔断音")
    ear = next(
        r["result"]["data"]["ticket_ref"]
        for r in rows
        if r["name"] == "create_service_request"
    )
    reply, rows = await turn("台灯的维修进度现在怎样了？")
    assert calls == 2 and rows[0]["result"]["data"]["ticket_ref"] == lamp
    assert "台灯" in reply and "耳机已经修好" not in reply
    _, rows = await turn("这个工单有回复吗？")
    assert calls == 2 and rows[0]["result"]["data"]["ticket_ref"] == lamp
    first_message = "QA 请核对台灯插头 " + str(chat)
    await turn("补充说明：" + first_message)
    await turn("查看耳机记录", {"kind": "service_status", "record_ref": ear})
    second_message = "QA 耳机需要进一步检测 " + str(chat)
    _, rows = await turn("补充说明：" + second_message)
    assert rows[0]["result"]["data"]["ticket_ref"] == ear
    with db() as c:
        for message, ref in [(first_message, lamp), (second_message, ear)]:
            saved = c.execute(
                "SELECT ticket FROM ticket_message WHERE body=%s", (message,)
            ).fetchall()
            assert len(saved) == 1 and str(saved[0]["ticket"]) == ref
    _, rows = await turn("查看我的维修服务记录")
    choices = rows[0]["result"]["data"]["items"]
    assert len(choices) >= 2
    _, rows = await turn("第二条的回复呢？")
    assert rows[0]["result"]["data"]["ticket_ref"] == choices[1]["id"]
    _, rows = await turn("第九条呢？")
    assert not rows
    with db() as c:
        attempts = c.execute(
            "SELECT count(*) n FROM usage_attempt WHERE task=%s", (str(chat),)
        ).fetchone()["n"]
    assert attempts == 0 and calls == 2 and not sequence
    out = ROOT / "artifacts/service-context"
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "status": "passed",
        "mode": "scripted model choice + actual LangGraph/MCP/PG service flow; not a model score",
        "chat": str(chat),
        "owner": owner,
        "ear": ear,
        "lamp": lamp,
        "model_attempts": attempts,
        "scripted_decisions": calls,
        "turns": turns,
    }
    (out / "result.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str)
    )
    print(
        json.dumps(
            {k: v for k, v in report.items() if k not in {"turns", "owner"}},
            ensure_ascii=False,
        )
    )


asyncio.run(main())
