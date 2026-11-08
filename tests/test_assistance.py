import asyncio
import pytest
from uuid import uuid4
from aftercare import agent
from aftercare.db import db, scope, emit
from conftest import signed, invoke
from test_shopping import guest
from test_shopping_conversation import new_chat


def test_compare_and_cart_are_real_read_only_and_scoped():
    with guest() as a, guest() as b:
        result = invoke(a, "compare_products", product_ids=[83000, 83009])
        assert [p["id"] for p in result["items"]] == [83000, 83009]
        prices = next(r for r in result["rows"] if r["kind"] == "money")
        assert len(prices["values"]) == 2
        for i, p in enumerate(result["items"]):
            actual = invoke(a, "get_product", product_id=p["id"])
            assert prices["values"][i] == actual["price_cents"]
        assert (
            a.post(
                "/api/tools/compare_products", json={"product_ids": [83000, 83000]}
            ).status_code
            == 409
        )
        preview = invoke(a, "prepare_cart_addition", product_id=83009, quantity=2)
        assert preview["requires_customer_selection"] is True
        assert invoke(a, "get_cart")["lines"] == []
        a.post(
            "/api/shopping/cart",
            json={"sku": "AC-SKU-18", "previous": 0, "quantity": 2},
        ).raise_for_status()
        cart = invoke(a, "get_cart")
        assert cart["quantity"] == 2 and cart["total_cents"] == 13600
        assert invoke(b, "get_cart")["lines"] == []
    with signed("demo6", "reference") as r:
        assert (
            r.post("/api/tools/get_cart", json={}).json()["code"]
            == "CAPABILITY_UNAVAILABLE"
        )


def test_service_order_status_does_not_invent_delivery():
    with guest() as a, guest() as b:
        preview = a.get("/api/shopping/preview?sku=AC-SKU-01&quantity=1").json()
        order = (
            a.post(
                "/api/shopping/buy-now",
                json={
                    "sku": "AC-SKU-01",
                    "quantity": 1,
                    "version": preview["version"],
                    "operation": str(uuid4()),
                },
            )
            .raise_for_status()
            .json()
        )
        info = invoke(a, "get_order_service_status", order_ref=order["order_ref"])
        assert info["status"] == "待自提" and info["fulfillment"] == "到店自提"
        assert (
            info["tracking_available"] is False
            and "无快递轨迹" in info["tracking_note"]
        )
        item = info["items"][0]["order_item_ref"]
        assert (
            invoke(a, "get_order_service_status", order_item_ref=item)["status"]
            == "待自提"
        )
        assert (
            b.post(
                "/api/tools/get_order_service_status", json={"order_item_ref": item}
            ).status_code
            == 409
        )
        assert (
            a.post(
                "/api/tools/get_order_service_status",
                json={"order_ref": order["order_ref"], "order_item_ref": item},
            ).status_code
            == 409
        )
        assert a.get("/api/shopping/orders?state=pickup").json()["total"] == 1
        a.post("/api/shopping/pickup/" + order["order_ref"], json={}).raise_for_status()
        assert (
            invoke(a, "get_order_service_status", order_ref=order["order_ref"])[
                "status"
            ]
            == "已完成"
        )


def test_ticket_followup_preserves_exact_text_and_deduplicates():
    with signed("demo6", "mall") as a, signed("demo2", "mall") as b:
        service = invoke(
            a,
            "create_service_request",
            category="INVOICE",
            description="QA 发票咨询 " + str(uuid4()),
        )
        args = {
            "ticket_ref": service["ticket_ref"],
            "message": "补充：请客服核对抬头，不要自动开票。",
            "message_key": str(uuid4()),
        }
        first = invoke(a, "append_service_message", **args)
        repeated = invoke(a, "append_service_message", **args)
        assert repeated["version"] == first["version"]
        assert len([m for m in first["messages"] if m["body"] == args["message"]]) == 1
        assert b.post("/api/tools/append_service_message", json=args).status_code == 409
        assert (
            a.post(
                "/api/tools/append_service_message",
                json={**args, "message": "不同内容"},
            ).json()["code"]
            == "PAYLOAD_CONFLICT"
        )


def test_feedback_is_private_customer_written_and_visible_to_operator():
    chat = uuid4()
    with db() as c:
        c.execute(
            "INSERT INTO chat(id,owner,shop,title,external_driver) VALUES(%s,'demo6','mall','QA Feedback',true)",
            (chat,),
        )
        s = scope("demo6", "mall")
        emit(c, s, "user", {"message": "QA 如何比较商品"}, chat)
        emit(c, s, "assistant", {"message": "QA 可比较已提供的参数"}, chat)
        event = c.execute(
            "SELECT id FROM event WHERE chat=%s AND kind='assistant'", (chat,)
        ).fetchone()["id"]
    with (
        signed("demo6", "mall") as a,
        signed("demo2", "mall") as b,
        signed("demo6", "reference") as other,
        signed("operator", "mall") as op,
    ):
        body = {"event_id": event, "rating": -1, "comment": "QA 需要更详细的区别说明"}
        assert a.post("/api/feedback", json=body).status_code == 200
        assert a.post("/api/feedback", json=body).status_code == 200
        rows = a.get(f"/api/chats/{chat}/feedback").json()
        assert rows == [body]
        assert b.post("/api/feedback", json=body).status_code == 404
        assert other.get(f"/api/chats/{chat}/feedback").status_code == 404
        assert op.post("/api/feedback", json=body).status_code == 403
        assert b.get("/api/ops/quality").status_code == 403
        quality = op.get("/api/ops/quality").raise_for_status().json()
        assert any(
            r["event_id"] == event and r["comment"] == body["comment"]
            for r in quality["items"]
        )
        a.post(
            "/api/feedback", json={**body, "rating": 1, "comment": ""}
        ).raise_for_status()
        assert a.get(f"/api/chats/{chat}/feedback").json()[0]["rating"] == 1


def test_explicit_ui_intent_is_validated_and_checkpoint_references_follow_latest_products(
    monkeypatch,
):
    async def no_model(*args):
        raise AssertionError("these explicit actions require no model")

    monkeypatch.setattr(agent, "completion", no_model)
    chat = new_chat()
    job = {"chat": chat, "owner": "demo6", "shop": "mall"}
    for text in ["推荐鼠标", "对比前两款", "推荐保温杯", "第一款加入购物车"]:
        reply = asyncio.run(agent.run({**job, "id": uuid4(), "input": text}))
    assert "保温杯" in reply
    with db() as c:
        row = c.execute(
            "SELECT body FROM event WHERE chat=%s AND kind='tool' AND body->>'name'='prepare_cart_addition' ORDER BY id DESC LIMIT 1",
            (chat,),
        ).fetchone()
        assert "保温杯" in row["body"]["result"]["data"]["product"]["name"]
    with guest() as a:
        for intent in [
            {"kind": "compare", "product_ids": [83000]},
            {"kind": "cart_preview", "product_ids": [83000, 83009]},
            {"kind": "compare", "product_ids": [83000, 83000]},
            {"kind": "product_detail", "product_ids": [-1]},
        ]:
            r = a.post(
                "/api/messages",
                json={
                    "message": "QA 测试选择",
                    "message_id": str(uuid4()),
                    "customer_intent": intent,
                },
            )
            assert r.status_code == 422


def test_agent_registers_and_appends_to_same_ticket_without_model(monkeypatch):
    async def no_model(*args):
        raise AssertionError("explicit customer request should not need model")

    monkeypatch.setattr(agent, "completion", no_model)
    chat = new_chat()
    job = {"chat": chat, "owner": "demo6", "shop": "mall"}
    first = asyncio.run(
        agent.run(
            {
                **job,
                "id": uuid4(),
                "input": "帮我登记发票咨询，订单抬头需要客服核对 " + str(uuid4()),
            }
        )
    )
    assert "已登记" in first
    key = uuid4()
    follow = {**job, "id": key, "input": "补充：请先确认抬头再开票"}
    one = asyncio.run(agent.run(follow))
    two = asyncio.run(agent.run(follow))
    assert one == two and "原服务单" in one
    with db() as c:
        assert (
            c.execute(
                "SELECT count(*) n FROM ticket_message WHERE message_key=%s", (key,)
            ).fetchone()["n"]
            == 1
        )


@pytest.mark.parametrize("request_text", ["不要帮我申请维修", "别转人工"])
def test_negative_service_request_cannot_create_ticket(monkeypatch, request_text):
    calls = []

    async def attempted(messages, schemas):
        import json

        calls.append(1)
        if len(calls) == 1:
            return {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "s",
                        "type": "function",
                        "function": {
                            "name": "create_service_request",
                            "arguments": json.dumps(
                                {"category": "REPAIR", "description": "请求维修"}
                            ),
                        },
                    }
                ],
            }
        assert "CUSTOMER_DECLINED_SERVICE" in messages[-1]["content"]
        return {"role": "assistant", "content": "好的，暂时不登记维修。"}

    monkeypatch.setattr(agent, "completion", attempted)
    chat = new_chat()
    reply = asyncio.run(
        agent.run(
            {
                "chat": chat,
                "id": uuid4(),
                "owner": "demo6",
                "shop": "mall",
                "input": request_text,
            }
        )
    )
    assert "不登记" in reply
    with db() as c:
        assert (
            c.execute(
                "SELECT count(*) n FROM event WHERE chat=%s AND kind='tool' AND body->>'name'='create_service_request'",
                (chat,),
            ).fetchone()["n"]
            == 0
        )
