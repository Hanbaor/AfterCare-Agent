from uuid import uuid4
import asyncio

import httpx

from aftercare import agent
from aftercare.db import db
from conftest import ORIGIN


def test_public_catalog_is_published_and_contains_only_store_fields():
    with httpx.Client(base_url=ORIGIN, trust_env=False) as visitor:
        rows = visitor.get("/api/catalog").raise_for_status().json()
        assert len(rows) == 12
        assert all(
            {"id", "name", "category", "price_cents"} <= set(row) for row in rows
        )
        detail = visitor.get("/api/catalog/83000").raise_for_status().json()
        assert detail["name"] == "监听耳机丝绒替换耳罩"
        assert [(v["sku"], v["price_cents"]) for v in detail["variants"]] == [
            ("AC-SKU-00", 5000),
            ("AC-SKU-01", 5100),
        ]
        assert visitor.get("/api/catalog/0").status_code == 404
        assert visitor.get("/api/chats").status_code == 401


def test_forged_selected_item_stops_before_model(monkeypatch):
    async def forbidden(*_):
        raise AssertionError("A foreign item must not reach the model")

    monkeypatch.setattr(agent, "completion", forbidden)
    with db() as c:
        chat = c.execute(
            "INSERT INTO chat(id,owner,shop,title,order_item_ref) VALUES(gen_random_uuid(),'demo2','mall','QA foreign item','9001000') RETURNING id"
        ).fetchone()["id"]
    job = {
        "id": uuid4(),
        "chat": chat,
        "owner": "demo2",
        "shop": "mall",
        "order_item_ref": "9001000",
        "input": "这件商品能退吗？",
    }
    reply = asyncio.run(agent.run(job))
    assert "无法核对" in reply
    with db() as c:
        events = c.execute(
            "SELECT body FROM event WHERE chat=%s ORDER BY id", (chat,)
        ).fetchall()
    assert len(events) == 1
    assert events[0]["body"]["name"] == "check_return_eligibility"
    assert not events[0]["body"]["result"]["ok"]


def test_whole_line_amount_comes_from_quote():
    evidence = {
        "check_return_eligibility": {
            "ok": True,
            "data": {
                "quantity": 3,
                "amount_cents": 14700,
                "title": "无线耳机",
                "sku": "AC-SKU-00",
                "decision": "ELIGIBLE",
                "eligible": True,
            },
        }
    }
    reply = agent.grounded_reply("每台147元，3台441元。", evidence, "这项多少钱？")
    assert "3 件" in reply and "147.00 元" in reply and "441" not in reply
