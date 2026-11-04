"""Kill a test host after the real MCP success arrives, before its graph checkpoint."""

import asyncio
import json
import subprocess
import sys
from uuid import uuid4

from aftercare import agent
from aftercare.db import db
from aftercare.dataset import connect
from conftest import fixture_order, signed


def test_crash_between_commit_and_checkpoint(monkeypatch):
    order, item = fixture_order("mall")
    with db() as c:
        chat = c.execute(
            "INSERT INTO chat(id,owner,shop,title,external_driver) VALUES(gen_random_uuid(),'demo6','mall','崩溃窗口',true) RETURNING id"
        ).fetchone()["id"]

    async def scripted(messages, schemas):
        if messages[-1]["role"] == "tool":
            return {"role": "assistant", "content": "等待确认。"}
        return {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "p",
                    "type": "function",
                    "function": {
                        "name": "prepare_return_application",
                        "arguments": json.dumps(
                            {
                                "order_item_ref": item,
                                "reason_code": "QUALITY",
                                "reason": "右边无声",
                            }
                        ),
                    },
                }
            ],
        }

    monkeypatch.setattr(agent, "completion", scripted)
    initial = dict(chat=chat, owner="demo6", shop="mall", id=uuid4(), input="整项退货")
    asyncio.run(agent.run(initial))
    with db() as c:
        a = c.execute(
            "SELECT * FROM action WHERE shop='mall' AND item=%s", (item,)
        ).fetchone()
    ref = str(a["id"])
    with signed("demo6", "mall") as browser:
        browser.post(
            "/api/confirm/" + ref,
            json={"hash": a["hash"], "version": a["version"], "approve": True},
        ).raise_for_status()
    job = dict(
        initial, chat=str(chat), id=str(uuid4()), input="网页已批准原方案 " + ref
    )
    child = """
import asyncio,sys,json,os
from mcp import Client
from aftercare.agent import run
original=Client.call_tool
async def stop_after_receipt(self,name,*args,**kwargs):
    r=await original(self,name,*args,**kwargs)
    if name=='commit_return_application' and r.structured_content['data']['state']=='SUCCEEDED':
        os._exit(71)
    return r
Client.call_tool=stop_after_receipt
asyncio.run(run(json.loads(sys.argv[1])))
"""
    p = subprocess.run([sys.executable, "-c", child, json.dumps(job)], timeout=90)
    assert p.returncode == 71
    reply = asyncio.run(agent.run(job))
    with connect() as c, c.cursor() as q:
        q.execute("SELECT id FROM oms_order_return_apply WHERE order_id=%s", (order,))
        records = q.fetchall()
    assert len(records) == 1 and str(records[0][0]) in reply
    print("checkpoint crash recovered", ref, records[0][0])
