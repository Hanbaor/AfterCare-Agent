"""Actual mall + MCP + checkpoint integration, isolated customer records."""

import asyncio
from uuid import uuid4
import pytest
from fastapi import HTTPException
from aftercare import agent, cart_commands
from aftercare.db import db, scope, emit
from aftercare.conversation import shopping_request
from test_shopping import guest
from conftest import invoke


def chat_for(c):
    owner = c.get("/api/me").json()["owner"]
    chat = uuid4()
    with db() as d:
        d.execute(
            "INSERT INTO chat(id,owner,shop,title,external_driver) VALUES(%s,%s,'mall','QA cart conversation',true)",
            (chat, owner),
        )
    return {"owner": owner, "shop": "mall", "chat": chat}


def say(job, text):
    return asyncio.run(agent.run({**job, "id": uuid4(), "input": text}))


def seed(c, sku="AC-SKU-18", quantity=3):
    c.post(
        "/api/shopping/cart", json={"sku": sku, "previous": 0, "quantity": quantity}
    ).raise_for_status()


def no_model(monkeypatch):
    async def fail(*a, **kw):
        raise AssertionError("Explicit cart intent must not call model")

    monkeypatch.setattr(agent, "completion", fail)


def test_user_removal_transcript_changes_cart_and_status_is_grounded(monkeypatch):
    no_model(monkeypatch)
    with guest() as c:
        seed(c)
        job = chat_for(c)
        say(job, "购物车里有什么")
        reply = say(job, "我又不想要了，给我移出购物车吧")
        assert "已移出" in reply and c.get("/api/shopping/cart").json()["lines"] == []
        assert "已移出" in say(job, "删了吗？")
        assert c.get("/api/shopping/orders").json()["total"] == 0


def test_multi_variant_clarification_survives_checkpoint_and_changes_only_selected(
    monkeypatch,
):
    no_model(monkeypatch)
    with guest() as c:
        seed(c, "AC-SKU-18", 3)
        seed(c, "AC-SKU-19", 2)
        job = chat_for(c)
        reply = say(job, "把购物车里的鼠标移除")
        assert "几种可能" in reply
        bag = c.get("/api/shopping/cart").json()
        assert len(bag["lines"]) == 2
        selected = bag["lines"][1]
        assert "已移出" in say(job, selected["variant_label"] + "的")
        remaining = c.get("/api/shopping/cart").json()["lines"]
        assert len(remaining) == 1 and remaining[0]["sku"] != selected["sku"]
        assert "数量已改为 1 件" in say(job, "剩下的只留一件")
        assert c.get("/api/shopping/cart").json()["lines"][0]["quantity"] == 1
        say(job, "再加一件")
        assert c.get("/api/shopping/cart").json()["lines"][0]["quantity"] == 2


def test_negation_question_unmatched_item_and_mixed_commands_do_not_write(monkeypatch):
    no_model(monkeypatch)
    with guest() as c:
        seed(c)
        job = chat_for(c)
        for text in [
            "不要删购物车里的鼠标",
            "怎么移除购物车商品？",
            "把购物车里的耳机删掉",
            "把航母从购物车删掉",
            "购物车鼠标删掉，耳机改成一件",
        ]:
            say(job, text)
            assert c.get("/api/shopping/cart").json()["lines"][0]["quantity"] == 3
        say(job, "清空购物车")
        assert c.get("/api/shopping/cart").json()["lines"] == []


def test_merchant_receipt_survives_lost_response_replay_and_later_cart_change(
    monkeypatch,
):
    with guest() as c, guest() as other:
        seed(c)
        s = scope(c.get("/api/me").json()["owner"], "mall")
        op = uuid4()
        payload = {
            "mode": "set",
            "sku": "AC-SKU-18",
            "previous": 3,
            "quantity": 0,
            "version": None,
        }
        cart_commands.prepare(s, op, payload)
        original = cart_commands.merchant

        def lost(path, **kw):
            out = original(path, **kw)
            if path == "cart-commands":
                raise HTTPException(
                    503, "simulated response loss after merchant committed"
                )
            return out

        monkeypatch.setattr(cart_commands, "merchant", lost)
        outcome = cart_commands.execute(s, op)
        assert outcome["state"] == "APPLIED" and outcome["cart"]["lines"] == []
        seed(c, quantity=2)
        repeated = cart_commands.execute(s, op)
        assert repeated["receipt"] == outcome["receipt"]
        assert repeated["cart"]["lines"][0]["quantity"] == 2
        assert (
            other.post(
                "/api/tools/get_cart_command", json={"command_ref": str(op)}
            ).json()["code"]
            == "NOT_FOUND"
        )
        with pytest.raises(Exception, match="已固定"):
            cart_commands.prepare(s, op, {**payload, "quantity": 1})
        assert c.get("/api/shopping/cart").json()["lines"][0]["quantity"] == 2


def test_stale_quantity_never_overwrites_new_cart_and_unissued_operation_rejected():
    with guest() as c:
        seed(c)
        s = scope(c.get("/api/me").json()["owner"], "mall")
        op = uuid4()
        cart_commands.prepare(
            s,
            op,
            {
                "mode": "set",
                "sku": "AC-SKU-18",
                "previous": 3,
                "quantity": 0,
                "version": None,
            },
        )
        c.post(
            "/api/shopping/cart",
            json={"sku": "AC-SKU-18", "previous": 3, "quantity": 5},
        ).raise_for_status()
        assert (
            c.post(
                "/api/tools/apply_cart_command", json={"command_ref": str(op)}
            ).json()["code"]
            == "CART_CONFLICT"
        )
        assert (
            c.post(
                "/api/tools/apply_cart_command", json={"command_ref": str(uuid4())}
            ).json()["code"]
            == "NOT_FOUND"
        )
        assert c.get("/api/shopping/cart").json()["lines"][0]["quantity"] == 5


def test_confirmed_cart_card_is_durable_scoped_and_cannot_change_product():
    with guest() as c, guest() as other:
        job = chat_for(c)
        s = scope(job["owner"], "mall")
        preview = invoke(c, "prepare_cart_addition", product_id=83009, quantity=2)
        with db() as d:
            emit(
                d,
                s,
                "tool",
                {
                    "name": "prepare_cart_addition",
                    "result": {"ok": True, "data": preview},
                },
                job["chat"],
            )
            event = d.execute(
                "SELECT max(id) id FROM event WHERE chat=%s", (job["chat"],)
            ).fetchone()["id"]
        body = {
            "operation": str(uuid4()),
            "source_event": event,
            "sku": preview["product"]["variants"][0]["sku"],
            "previous": 0,
            "quantity": 2,
        }
        assert other.post("/api/shopping/cart-commands", json=body).status_code == 404
        assert (
            c.post(
                "/api/shopping/cart-commands", json={**body, "sku": "AC-SKU-00"}
            ).status_code
            == 409
        )
        applied = (
            c.post("/api/shopping/cart-commands", json=body).raise_for_status().json()
        )
        restored = c.get("/api/shopping/cart-commands/event/" + str(event)).json()
        assert restored["receipt"] == applied["receipt"]
        assert (
            other.get("/api/shopping/cart-commands/event/" + str(event)).json()["state"]
            == "UNCONFIRMED"
        )
        assert (
            c.post("/api/shopping/cart-commands", json=body).json()["receipt"]
            == applied["receipt"]
        )
        assert (
            c.post(
                "/api/shopping/cart-commands", json={**body, "operation": str(uuid4())}
            ).json()["receipt"]
            == applied["receipt"]
        )
        assert c.get("/api/shopping/cart").json()["lines"][0]["quantity"] == 2


@pytest.mark.parametrize(
    "text",
    [
        "我想买点东西",
        "我想买点东西，有什么推荐的吗",
        "随便看看",
        "不知道买啥",
        "有什么推荐的吗",
        "推荐一下",
        "我想买个东西",
    ],
)
def test_vague_shopping_never_becomes_literal_product_query(text):
    req = shopping_request(text)
    assert req is not None and req["keyword"] == "" and req["browse"]


def test_shopping_preferences_are_collected_across_turns():
    req = shopping_request("我想买点东西")
    req = shopping_request("预算两百以内", req)
    assert req["keyword"] == "" and req["max_price_cents"] == 20000
    req = shopping_request("鼠标", req)
    assert req["keyword"] == "鼠标" and req["max_price_cents"] == 20000
    req = shopping_request("换成耳机吧", req)
    assert req["keyword"] == "耳机" and req["max_price_cents"] == 20000


def test_thanks_after_clarification_is_not_authorization_even_when_cart_changes(
    monkeypatch,
):
    no_model(monkeypatch)
    with guest() as c:
        seed(c, "AC-SKU-18", 3)
        seed(c, "AC-SKU-19", 2)
        job = chat_for(c)
        assert "几种可能" in say(job, "把购物车鼠标移除")
        c.post(
            "/api/shopping/cart",
            json={"sku": "AC-SKU-19", "previous": 2, "quantity": 0},
        ).raise_for_status()
        assert "保留购物车" in say(job, "谢谢")
        assert c.get("/api/shopping/cart").json()["lines"][0]["quantity"] == 3


def test_rejected_command_stays_rejected_if_cart_later_matches_old_quantity():
    with guest() as c:
        seed(c)
        s = scope(c.get("/api/me").json()["owner"], "mall")
        op = uuid4()
        cart_commands.prepare(
            s,
            op,
            {
                "mode": "set",
                "sku": "AC-SKU-18",
                "previous": 3,
                "quantity": 0,
                "version": None,
            },
        )
        c.post(
            "/api/shopping/cart",
            json={"sku": "AC-SKU-18", "previous": 3, "quantity": 4},
        ).raise_for_status()
        with pytest.raises(Exception, match="已变化"):
            cart_commands.execute(s, op)
        assert cart_commands.result(s, op)["state"] == "CONFLICT"
        c.post(
            "/api/shopping/cart",
            json={"sku": "AC-SKU-18", "previous": 4, "quantity": 3},
        ).raise_for_status()
        with pytest.raises(Exception, match="已变化"):
            cart_commands.execute(s, op)
        assert c.get("/api/shopping/cart").json()["lines"][0]["quantity"] == 3


def test_model_cannot_execute_an_old_pending_command(monkeypatch):
    with guest() as c:
        seed(c)
        job = chat_for(c)
        s = scope(job["owner"], "mall")
        op = uuid4()
        cart_commands.prepare(
            s,
            op,
            {
                "mode": "set",
                "sku": "AC-SKU-18",
                "previous": 3,
                "quantity": 0,
                "version": None,
            },
        )
        count = 0

        async def fake(messages, schemas):
            nonlocal count
            import json

            count += 1
            if count == 1:
                return {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "bad",
                            "type": "function",
                            "function": {
                                "name": "apply_cart_command",
                                "arguments": json.dumps({"command_ref": str(op)}),
                            },
                        }
                    ],
                }
            assert "CART_CUSTOMER_COMMAND_REQUIRED" in messages[-1]["content"]
            return {"role": "assistant", "content": "请说明要核对的购买记录。"}

        monkeypatch.setattr(agent, "completion", fake)
        say(job, "帮我核对购买记录")
        assert c.get("/api/shopping/cart").json()["lines"][0]["quantity"] == 3


def test_shopping_corrections_and_negation_do_not_reuse_rejected_product():
    previous = {"keyword": "鼠标", "max_price_cents": 10000}
    assert shopping_request("不要鼠标了，改看耳机", previous)["keyword"] == "耳机"
    assert shopping_request("不是鼠标，是耳机", previous)["keyword"] == "耳机"
    assert shopping_request("我不想买鼠标了", previous)["declined"]
    assert shopping_request("不要鼠标了，换成咖啡机吧", previous)["keyword"] == "咖啡机"


def test_new_product_card_clears_old_cart_deletion_clarification(monkeypatch):
    no_model(monkeypatch)
    with guest() as c:
        seed(c, "AC-SKU-18", 3)
        seed(c, "AC-SKU-19", 2)
        job = chat_for(c)
        assert "几种可能" in say(job, "把购物车鼠标移除")
        asyncio.run(
            agent.run(
                {
                    **job,
                    "id": uuid4(),
                    "input": "查看耳机加入卡",
                    "customer_intent": {
                        "kind": "cart_preview",
                        "product_ids": [83000],
                        "quantity": 1,
                    },
                }
            )
        )

        async def social(*args, **kwargs):
            return {"role": "assistant", "content": "请在商品卡上选择规格。"}

        monkeypatch.setattr(agent, "completion", social)
        say(job, c.get("/api/shopping/cart").json()["lines"][1]["variant_label"] + "的")
        assert {
            l["sku"]: l["quantity"] for l in c.get("/api/shopping/cart").json()["lines"]
        } == {"AC-SKU-18": 3, "AC-SKU-19": 2}
