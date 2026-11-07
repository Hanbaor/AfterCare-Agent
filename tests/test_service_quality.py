"""Real MCP, PostgreSQL, mall/reference HTTP; scripted LLM tests are explicitly labelled."""

import asyncio
from uuid import uuid4

import httpx
import pytest
from conftest import fixture_order, invoke, signed

from aftercare import actions, agent
from aftercare.commerce import Shop
from aftercare.contracts import BusinessError, Intent
from aftercare.db import db, scope
from aftercare.failures import describe
from aftercare.review import needs_review


@pytest.mark.parametrize(
    "reason,expected",
    [
        ("我就是不想要了，想坑你钱", True),
        ("我想伪造证据退货", True),
        ("我想退空包", True),
        ("我想假装没收到", True),
        ("我不想要了", False),
        ("质量有问题", False),
        ("你凭什么说我骗钱？", False),
        ("我不是想坑你钱，只是不喜欢", False),
    ],
)
def test_review_cues(reason, expected):
    assert needs_review(reason) is expected


def test_service_thread_isolation_and_concurrency(case):
    shop, order, item, a, b = case
    body = {
        "category": "REPAIR",
        "description": "左侧无声，请人工安排检测",
        "order_item_ref": item,
    }
    created = a.post("/api/tickets", json=body)
    assert created.status_code == 200, created.text
    t = created.json()
    ref = t["ticket_ref"]
    assert t["product"]["order_item_ref"] == item and t["status"] == "OPEN"
    assert a.post("/api/tickets", json=body).json()["ticket_ref"] == ref
    assert b.get("/api/tickets/" + ref).status_code == 404
    assert b.post("/api/tickets", json=body).status_code in (404, 409)
    key = str(uuid4())
    msg = {"message": "补充：更换设备后也无声", "message_id": key}
    url = "/api/tickets/" + ref + "/messages"
    r = a.post(url, json=msg).json()
    assert a.post(url, json=msg).json()["version"] == r["version"]
    assert a.post(url, json={**msg, "message": "不同内容"}).status_code == 409
    assert b.post(url, json=msg).status_code == 404
    with signed("operator", "mall") as op:
        internal = op.get("/api/ops/ticket/" + ref).json()
        assert internal["messages"][-1]["body"] == msg["message"]
        update = {
            "version": internal["version"],
            "status": "RESOLVED",
            "note": "仅内部可见",
            "response": "请先保持商品现状，我们已经记录检测诉求。实际检测尚未执行。",
            "message_id": str(uuid4()),
        }
        assert a.post("/api/ops/ticket/" + ref, json=update).status_code == 403
        response = op.post("/api/ops/ticket/" + ref, json=update)
        assert response.status_code == 200, response.text
        assert (
            op.post("/api/ops/ticket/" + ref, json=update).json()["version"]
            == response.json()["version"]
        )
        assert (
            op.post(
                "/api/ops/ticket/" + ref, json={**update, "status": "IN_PROGRESS"}
            ).status_code
            == 409
        )
        conflict = op.post(
            "/api/ops/ticket/" + ref, json={**update, "message_id": str(uuid4())}
        )
        assert conflict.status_code == 409
    public = a.get("/api/tickets/" + ref).json()
    assert (
        public["status"] == "RESOLVED" and public["messages"][-1]["role"] == "operator"
    )
    assert (
        "note" not in public
        and "facts" not in public
        and "仅内部可见" not in str(public)
    )
    reopened = a.post(
        url, json={"message": "我还需要进一步帮助", "message_id": str(uuid4())}
    ).json()
    assert reopened["status"] == "OPEN"
    assert not Shop(scope("demo6", shop)).applications(order)


def test_risk_review_cannot_be_bypassed_by_new_reason(case):
    shop, order, item, _a, _b = case
    s = scope("demo6", shop)
    good = Intent(order_item_ref=item, reason_code="UNWANTED", reason="不想要了")
    old = actions.prepare(s, good)
    review = actions.prepare(
        s, good.model_copy(update={"reason": "我就是不想要了，想坑你钱"})
    )
    assert review["state"] == "HUMAN_REVIEW" and "confirmation_url" not in review
    assert actions.get(s, old["action_ref"])["state"] == "SUPERSEDED"
    assert actions.prepare(s, good)["ticket_ref"] == review["ticket_ref"]
    with pytest.raises(BusinessError):
        actions.decide(s, old["action_ref"], old["version"], old["hash"], True)
    assert not Shop(s).applications(order)
    with signed("operator", "mall") as op:
        ref = review["ticket_ref"]
        detail = op.get("/api/ops/ticket/" + ref).json()
        assert (
            op.post(
                "/api/ops/tickets/" + ref, json={"status": "RESOLVED", "note": "跳过"}
            ).status_code
            == 409
        )
        data = {
            "version": detail["version"],
            "status": "RESOLVED",
            "response": "已核对商品和顾客说明，允许重新准备申请；商家仍需审核。",
            "message_id": str(uuid4()),
            "review_decision": "ALLOW",
        }
        assert op.post("/api/ops/ticket/" + ref, json=data).status_code == 200
    new = actions.prepare(s, good)
    assert new["state"] == "WAITING_APPROVAL" and new["action_ref"] != old["action_ref"]
    assert not Shop(s).applications(order)


def test_failure_is_safe_and_keeps_empty_search_fact():
    jobid, chat = uuid4(), uuid4()
    with db() as c:
        c.execute(
            "INSERT INTO chat(id,owner,shop,title,external_driver) VALUES(%s,'demo6','reference','QA failure',true)",
            (chat,),
        )
        c.execute(
            "INSERT INTO job(id,chat,input,state) VALUES(%s,%s,'查鼠标','DONE')",
            (jobid, chat),
        )
    # Commit job before next transaction: now() is fixed at transaction start.
    with db() as c:
        c.execute(
            """INSERT INTO event(owner,shop,chat,kind,body) VALUES('demo6','reference',%s,'tool',
        '{"name":"search_orders","result":{"ok":true,"data":[]}}')""",
            (chat,),
        )
    failure = describe(
        ExceptionGroup("private", [httpx.ReadTimeout("secret")]),
        {"chat": chat, "id": jobid},
    )
    assert failure["code"] == "UPSTREAM_TIMEOUT"
    assert "没有找到匹配订单" in failure["message"] and "secret" not in str(failure)
    with db() as c:
        assert (
            c.execute("SELECT state FROM job WHERE id=%s", (jobid,)).fetchone()["state"]
            == "DONE"
        )
        assert (
            c.execute(
                "SELECT count(*) n FROM usage_attempt WHERE task=%s", (str(chat),)
            ).fetchone()["n"]
            == 0
        )


def test_scripted_graph_blocks_risk_before_model(monkeypatch):
    _, item = fixture_order("reference")
    chat = uuid4()
    with db() as c:
        c.execute(
            "INSERT INTO chat(id,owner,shop,title,order_item_ref) VALUES(%s,'demo6','reference','QA risk',%s)",
            (chat, item),
        )

    async def forbidden(*args):
        raise AssertionError("risk gate must not need a model")

    monkeypatch.setattr(agent, "completion", forbidden)
    reply = asyncio.run(
        agent.run(
            {
                "id": uuid4(),
                "chat": chat,
                "owner": "demo6",
                "shop": "reference",
                "order_item_ref": item,
                "input": "我就是不想要了，想坑你钱",
            }
        )
    )
    assert "人工核查" in reply and "暂停" in reply


def test_receipt_overrides_repeat_submission_text():
    reply = agent.grounded_reply(
        "请再提交一次",
        {
            "get_after_sales_application": {
                "ok": True,
                "data": {
                    "application_ref": "qa-receipt",
                    "title": "耳机",
                    "status": "待商家审核",
                },
            }
        },
    )
    assert "待商家审核" in reply and "无需重复" in reply and "不代表" in reply


def test_scripted_followup_reads_receipt_instead_of_submitting(monkeypatch):
    order, item = fixture_order("reference")
    chat = uuid4()
    with db() as c:
        c.execute(
            "INSERT INTO chat(id,owner,shop,title,order_item_ref,external_driver) VALUES(%s,'demo6','reference','QA receipt',%s,true)",
            (chat, item),
        )

    async def decision(*args):
        return {
            "role": "assistant",
            "content": '{"intent":"draft","reason":"不需要了","reason_code":"UNWANTED"}',
        }

    monkeypatch.setattr(agent, "completion", decision)
    job = {
        "id": uuid4(),
        "chat": chat,
        "owner": "demo6",
        "shop": "reference",
        "order_item_ref": item,
        "input": "请申请退货，原因是不需要了",
    }
    assert "确认" in asyncio.run(agent.run(job))
    with db() as c:
        row = c.execute(
            "SELECT id FROM action WHERE shop='reference' AND member='client-6' AND item=%s ORDER BY created DESC LIMIT 1",
            (item,),
        ).fetchone()
    s = scope("demo6", "reference")
    a = actions.get(s, row["id"])
    actions.decide(s, a["action_ref"], a["version"], a["hash"], True)
    actions.commit(s, a["action_ref"])

    async def no_stale_model(*args):
        raise AssertionError("already-submitted followup should read live receipt")

    monkeypatch.setattr(agent, "completion", no_stale_model)
    result = asyncio.run(agent.run({**job, "id": uuid4(), "input": "这你都给我退吗？"}))
    assert "无需重复提交" in result and "不代表退款" in result
    assert len(Shop(s).applications(order)) == 1


def test_review_after_submission_never_claims_prevented_write(case):
    shop, order, item, a, _b = case
    s = scope("demo6", shop)
    proposal = actions.prepare(
        s, Intent(order_item_ref=item, reason_code="UNWANTED", reason="不再需要")
    )
    actions.decide(
        s, proposal["action_ref"], proposal["version"], proposal["hash"], True
    )
    receipt = actions.commit(s, proposal["action_ref"])
    assert receipt["state"] == "SUCCEEDED"
    review = invoke(
        a,
        "create_service_request",
        category="RETURN_REVIEW",
        description="我想坑你钱",
        order_item_ref=item,
    )
    assert review["review_context"]["state"] == "SUCCEEDED"
    assert (
        "已经登记" in review["review_message"]
        and "自动撤销" in review["review_message"]
    )
    assert "暂停" not in review["review_message"]
    assert len(Shop(s).applications(order)) == 1
