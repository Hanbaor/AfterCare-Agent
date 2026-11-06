import asyncio
from uuid import uuid4
import pytest
from aftercare import agent
from aftercare.conversation import cancels_return, shopping_request
from aftercare.db import db
from conftest import signed, invoke, fixture_order


def new_chat(shop="mall", item=None):
    ref = uuid4()
    with db() as c:
        c.execute(
            "INSERT INTO chat(id,owner,shop,title,order_item_ref,external_driver) VALUES(%s,'demo6',%s,'QA commerce conversation',%s,true)",
            (ref, shop, item),
        )
    return ref


def test_live_catalog_is_scoped_and_price_stock_are_verified():
    with signed("demo6", "mall") as a:
        found = invoke(
            a, "search_products", keyword="鼠标", max_price_cents=5000, limit=3
        )
        assert 0 < len(found["items"]) <= 3
        for item in found["items"]:
            actual = invoke(a, "get_product", product_id=item["id"])
            assert actual["name"] == item["name"] and actual["url"] == item["url"]
            candidates = [
                v
                for v in actual["variants"]
                if v["stock"] > 0 and v["price_cents"] <= 5000
            ]
            assert item["matching_variants"] == candidates
            assert item["price_cents"] == min(v["price_cents"] for v in candidates)
        assert invoke(a, "search_products", keyword="雷蛇 DeathAdder V2")["items"] == []
        assert (
            invoke(a, "search_products", keyword="鼠标", max_price_cents=1)["items"]
            == []
        )
        assert (
            a.post("/api/tools/get_product", json={"product_id": 1}).json()["code"]
            == "NOT_FOUND"
        )
        assert (
            a.post(
                "/api/tools/search_products",
                json={"keyword": "鼠标", "shop": "reference"},
            ).status_code
            != 200
        )
    with signed("demo6", "reference") as b:
        assert (
            b.post("/api/tools/search_products", json={"keyword": "鼠标"}).json()[
                "code"
            ]
            == "CAPABILITY_UNAVAILABLE"
        )


def test_user_transcript_switches_topics_and_uses_actual_catalog(monkeypatch):
    async def forbidden(*args, **kwargs):
        raise AssertionError(
            "explicit shopping/cancel/greeting must not generate unsupported model facts"
        )

    monkeypatch.setattr(agent, "completion", forbidden)
    chat = new_chat()
    prompts = [
        "我想退货",
        "我又不想退货了",
        "你好",
        "我想买个鼠标，有什么推荐的吗？",
        "游戏鼠标",
        "这些你们商城有吗？",
        "预算50元以内",
    ]
    replies = []
    for text in prompts:
        replies.append(
            asyncio.run(
                agent.run(
                    {
                        "id": uuid4(),
                        "chat": chat,
                        "owner": "demo6",
                        "shop": "mall",
                        "input": text,
                    }
                )
            )
        )
    assert "不继续办理" in replies[1] and "没有找到匹配" not in replies[1]
    assert "商城当前在售" in replies[3] and "¥" in replies[3]
    assert "缺少可核实的游戏性能参数" in replies[4]
    assert "雷蛇" not in replies[4] and "Arctis" not in replies[4]
    with db() as c:
        events = c.execute(
            "SELECT kind,body FROM event WHERE chat=%s ORDER BY id", (chat,)
        ).fetchall()
    tools = [e["body"] for e in events if e["kind"] == "tool"]
    assert all(t["name"] == "search_products" for t in tools)
    assert len(tools) == 4 and tools[-1]["arguments"]["max_price_cents"] == 5000


@pytest.mark.parametrize("shop", ["mall", "reference"])
def test_cancel_draft_stops_original_and_does_not_fake_merchant_cancellation(shop):
    order, item = fixture_order(shop)
    with signed("demo6", shop) as a, signed("demo2", shop) as b:
        draft = invoke(
            a,
            "prepare_return_application",
            order_item_ref=item,
            reason_code="UNWANTED",
            reason="买重复了",
        )
        assert (
            b.post(
                "/api/tools/cancel_return_draft",
                json={"action_ref": draft["action_ref"]},
            ).json()["code"]
            == "NOT_FOUND"
        )
        cancelled = invoke(a, "cancel_return_draft", action_ref=draft["action_ref"])
        assert cancelled["state"] == "CANCELLED"
        assert (
            invoke(a, "cancel_return_draft", action_ref=draft["action_ref"])["state"]
            == "CANCELLED"
        )
        assert not a.post(
            "/api/tools/commit_return_application",
            json={"action_ref": draft["action_ref"]},
        ).is_success
        draft = invoke(
            a,
            "prepare_return_application",
            order_item_ref=item,
            reason_code="UNWANTED",
            reason="还是需要退货，买重复了",
        )
        a.post(
            "/api/confirm/" + draft["action_ref"],
            json={"version": draft["version"], "hash": draft["hash"], "approve": True},
        ).raise_for_status()
        done = invoke(a, "commit_return_application", action_ref=draft["action_ref"])
        assert done["state"] == "SUCCEEDED"
        assert (
            invoke(a, "cancel_return_draft", action_ref=draft["action_ref"])["state"]
            == "SUCCEEDED"
        )
        assert len(invoke(a, "list_after_sales", order_ref=order)["applications"]) == 1


def test_cancel_releases_selected_item_and_preserves_checkpoint(monkeypatch):
    async def forbidden(*args, **kwargs):
        raise AssertionError("no model needed")

    monkeypatch.setattr(agent, "completion", forbidden)
    _, item = fixture_order("mall")
    chat = new_chat(item=item)
    job = {"chat": chat, "owner": "demo6", "shop": "mall", "order_item_ref": item}
    draft = asyncio.run(
        agent.run(
            {**job, "id": uuid4(), "input": "买重复了", "draft_reason_code": "UNWANTED"}
        )
    )
    assert "本人确认页" in draft
    reply = asyncio.run(agent.run({**job, "id": uuid4(), "input": "我又不想退货了"}))
    assert "方案已撤回" in reply
    # A new run reloads the persisted graph; old item must not be silently reused.
    reply = asyncio.run(agent.run({**job, "id": uuid4(), "input": "我想退货"}))
    assert "选择订单" in reply


def test_invalid_model_tool_arguments_are_repairable(monkeypatch):
    calls = []

    async def scripted(messages, schemas):
        calls.append(1)
        if len(calls) == 1:
            return {
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": "bad",
                        "type": "function",
                        "function": {"name": "search_orders", "arguments": "{bad-json"},
                    }
                ],
                "content": None,
            }
        assert (
            messages[-1]["role"] == "tool"
            and "INVALID_TOOL_ARGUMENTS" in messages[-1]["content"]
        )
        return {"role": "assistant", "content": "请提供需要核对的订单名称。"}

    monkeypatch.setattr(agent, "completion", scripted)
    reply = asyncio.run(
        agent.run(
            {
                "chat": new_chat(),
                "id": uuid4(),
                "owner": "demo6",
                "shop": "mall",
                "input": "帮我核对购买记录",
            }
        )
    )
    assert reply == "请提供需要核对的订单名称。" and len(calls) == 2


def test_request_hints_do_not_discard_brand_or_budget():
    assert cancels_return("我又不想退货了")
    assert not cancels_return("我想退货")
    assert shopping_request("我想买个鼠标，有什么推荐的吗？")["keyword"] == "鼠标"
    assert (
        shopping_request("雷蛇鼠标你们有吗？", {"keyword": "鼠标"})["keyword"]
        == "雷蛇鼠标"
    )
    assert (
        shopping_request("预算50元以内", {"keyword": "鼠标"})["max_price_cents"] == 5000
    )


def test_unsupported_model_performance_claim_is_replaced_by_catalog(monkeypatch):
    chat = new_chat()
    job = {"chat": chat, "owner": "demo6", "shop": "mall"}
    asyncio.run(agent.run({**job, "id": uuid4(), "input": "推荐游戏鼠标"}))

    async def fabricated(*args):
        return {
            "role": "assistant",
            "content": "推荐虚构品牌，DPI 达到 99999，专属 FPS 高性能。",
        }

    monkeypatch.setattr(agent, "completion", fabricated)
    reply = asyncio.run(
        agent.run({**job, "id": uuid4(), "input": "比较一下这两款，不要查订单"})
    )
    assert "99999" not in reply and "虚构品牌" not in reply
    assert "缺少可核实的游戏性能参数" in reply


def test_model_cannot_cancel_without_customer_request(monkeypatch):
    _, item = fixture_order("mall")
    with signed("demo6", "mall") as browser:
        draft = invoke(
            browser,
            "prepare_return_application",
            order_item_ref=item,
            reason_code="UNWANTED",
            reason="买重复了",
        )
        calls = []

        async def scripted(messages, schemas):
            import json

            calls.append(1)
            if len(calls) == 1:
                return {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "c",
                            "type": "function",
                            "function": {
                                "name": "cancel_return_draft",
                                "arguments": json.dumps(
                                    {"action_ref": draft["action_ref"]}
                                ),
                            },
                        }
                    ],
                }
            assert "CANCELLATION_REQUIRED" in messages[-1]["content"]
            return {"role": "assistant", "content": "请说明需要核对什么信息。"}

        monkeypatch.setattr(agent, "completion", scripted)
        asyncio.run(
            agent.run(
                {
                    "chat": new_chat(),
                    "id": uuid4(),
                    "owner": "demo6",
                    "shop": "mall",
                    "input": "帮我核对购买记录",
                }
            )
        )
        assert (
            invoke(browser, "get_action", action_ref=draft["action_ref"])["state"]
            == "WAITING_APPROVAL"
        )


def test_brand_and_usage_hints_remain_distinct():
    assert shopping_request("推荐雷蛇鼠标")["keyword"] == "雷蛇鼠标"
    assert shopping_request("推荐游戏鼠标")["keyword"] == "鼠标"
    assert (
        shopping_request("有 Logitech G Pro X Superlight 吗？")["keyword"]
        == "Logitech G Pro X Superlight"
    )
    assert shopping_request("推荐50元以内的鼠标")["max_price_cents"] == 5000
    assert shopping_request("推荐50元以内的鼠标")["keyword"] == "鼠标"
