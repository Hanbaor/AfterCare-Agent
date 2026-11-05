"""Verify shopping mutations against real mall and exercise persistent read failure over HTTP."""

import asyncio
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx
from aftercare import agent
from aftercare.client import call
from aftercare.db import db
from conftest import ORIGIN, signed
from evals.faults import injected


@contextmanager
def guest():
    with httpx.Client(
        base_url=ORIGIN, headers={"Origin": ORIGIN}, trust_env=False, timeout=20
    ) as client:
        assert client.post("/api/shopping/experience", json={}).is_success
        me = client.get("/api/me").json()
        client.headers["X-CSRF"] = me["csrf"]
        yield client


def test_stock_price_cart_conflict_and_double_checkout():
    with guest() as a, guest() as b:
        change = {"sku": "AC-SKU-03", "previous": 0, "quantity": 1}
        url = "/api/shopping/cart"
        bag = a.post(url, json=change).raise_for_status().json()
        assert b.get(url).json()["lines"] == []
        assert a.post(url, json=change).status_code == 409
        assert a.post(url, json={**change, "price_cents": 1}).status_code == 422
        checkout = {"version": bag["version"], "operation": str(uuid4())}
        newer = (
            a.post(url, json={**change, "previous": 1, "quantity": 2})
            .raise_for_status()
            .json()
        )
        assert a.post("/api/shopping/checkout", json=checkout).status_code == 409
        assert newer["total_cents"] == 10600
        checkout["version"] = newer["version"]
        with ThreadPoolExecutor(2) as pool:
            receipts = list(
                pool.map(
                    lambda _: (
                        a.post("/api/shopping/checkout", json=checkout)
                        .raise_for_status()
                        .json()
                    ),
                    range(2),
                )
            )
        assert receipts[0] == receipts[1] and a.get(url).json()["lines"] == []
        order = receipts[0]["order_ref"]
        assert b.post(f"/api/shopping/pickup/{order}", json={}).status_code == 404
        assert b.get("/api/shopping/orders").json()["total"] == 0
        waiting = a.get("/api/shopping/orders", params={"state": "pickup"}).json()
        assert waiting["total"] == 1 and waiting["items"][0]["amount_cents"] == 10600
        assert len(waiting["items"][0]["items"]) == 1
        assert (
            a.get("/api/shopping/orders", params={"state": "completed"}).json()["total"]
            == 0
        )
        assert a.post(f"/api/shopping/pickup/{order}", json={}).is_success
        assert (
            a.get("/api/shopping/orders", params={"state": "completed"}).json()["total"]
            == 1
        )
        assert (
            a.get("/api/shopping/orders", params={"state": "pickup"}).json()["total"]
            == 0
        )
        detail = a.post("/api/tools/get_order", json={"order_ref": order}).json()
        assert detail["status"] == "已完成" and len(detail["items"]) == 1
        quote = a.post(
            "/api/tools/check_return_eligibility",
            json={"order_item_ref": detail["items"][0]["order_item_ref"]},
        ).json()
        assert (
            quote["eligible"]
            and quote["quantity"] == 2
            and quote["amount_cents"] == 10600
        )


def test_repeated_read_failure_creates_one_visible_ticket(monkeypatch):
    with db() as c:
        chat = c.execute(
            "INSERT INTO chat VALUES(gen_random_uuid(),'demo1','mall','QA read outage') RETURNING id"
        ).fetchone()["id"]

    async def choose_read(messages, tools):
        return {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "read",
                    "type": "function",
                    "function": {
                        "name": "search_orders",
                        "arguments": '{"keyword":"耳机"}',
                    },
                }
            ],
        }

    monkeypatch.setattr(agent, "completion", choose_read)
    job = {
        "id": uuid4(),
        "owner": "demo1",
        "shop": "mall",
        "chat": chat,
        "input": "查一下我的耳机订单。",
    }
    with injected("persistent_order_read_failure") as faults:
        answer = asyncio.run(agent.run(job))
        assert faults.count("orders-503") == 2 and "工单号" in answer
    again = asyncio.run(
        call(
            "demo1",
            "mall",
            "create_handoff",
            {"case_ref": str(chat), "issue": "同一会话继续查询"},
        )
    )
    ticket = again["data"]["ticket_ref"]
    assert ticket in answer
    with signed("operator", "mall") as staff:
        records = [
            r
            for r in staff.get("/api/ops/tickets").json()
            if r["facts"].get("case_ref") == str(chat)
        ]
        assert len(records) == 1 and records[0]["id"] == ticket
        assert len(records[0]["facts"]["verified_steps"]) == 2
    with signed("demo1", "mall") as customer:
        assert customer.get("/api/tickets/" + ticket).json()["status"] == "OPEN"
