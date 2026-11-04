"""Offline decisions exercise the real graph, checkpointer and HTTP MCP path."""

import asyncio
from uuid import uuid4
from aftercare import agent
from aftercare.db import db
from aftercare.client import call


def test_checkpoint_replay(monkeypatch):
    jobid = uuid4()
    with db() as c:
        chat = c.execute(
            "INSERT INTO chat(id,owner,shop,title) VALUES(gen_random_uuid(),'demo1','reference','离线图执行验收') RETURNING id"
        ).fetchone()["id"]
    attempts = []

    async def scripted(messages, schemas):
        assert "search_orders" in {s["function"]["name"] for s in schemas}
        attempts.append(1)
        if messages[-1]["role"] == "tool":
            assert "BUY-900100" in messages[-1]["content"]
            return {
                "role": "assistant",
                "content": "已找到本人订单，请选择要办理的商品项。",
            }
        return {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "read1",
                    "type": "function",
                    "function": {
                        "name": "search_orders",
                        "arguments": '{"keyword":"耳机"}',
                    },
                }
            ],
        }

    monkeypatch.setattr(agent, "completion", scripted)
    job = {
        "chat": chat,
        "owner": "demo1",
        "shop": "reference",
        "id": jobid,
        "input": "查我的耳机",
    }

    async def roundtrip():
        reply = await agent.run(job)
        assert await agent.run(job) == reply
        assert len(attempts) == 2

    asyncio.run(roundtrip())


def test_unknown_identity_argument():
    r = asyncio.run(
        call("demo1", "reference", "search_orders", {"member_id": "client-2"})
    )
    assert not r["ok"] and r["error"]["code"] == "INVALID_ARGUMENT"


def test_unknown_receipt_overrides_unverified_model_text():
    reply = agent.grounded_reply(
        "申请已成功",
        {"commit_return_application": {"ok": True, "data": {"state": "UNKNOWN"}}},
    )
    assert "正在核对" in reply and "成功" not in reply
