"""Advice to contact a person is not a handoff; only a real ticket number is.

Scripted model decisions run through the real graph, MCP service and PostgreSQL.
"""

import asyncio
from uuid import uuid4

import pytest

from aftercare import agent, conversation
from aftercare.db import db


@pytest.mark.parametrize(
    "text",
    ["请直接转人工", "麻烦交给客服", "帮我联系客服", "需要人工核实这笔订单", "人工客服"],
)
def test_explicit_requests_route_straight_to_a_person(text):
    assert conversation.requests_handoff(text)


@pytest.mark.parametrize(
    "text",
    [
        "帮我查下状态，查不到再转人工",
        "如果商城一直读不到，就登记给人工处理",
        "能开专票吗？系统办不了的话请直接帮我转人工",
        "这边做不到就交给客服跟进",
    ],
)
def test_conditional_requests_wait_for_the_agent_to_check(text):
    assert conversation.conditional_handoff(text)
    assert not conversation.requests_handoff(text)


@pytest.mark.parametrize("text", ["不用转人工，告诉我就行", "先不找客服", "别转人工"])
def test_declined_requests_stay_declined(text):
    assert conversation.declines_service(text)
    assert not conversation.requests_handoff(text)


def test_only_past_tense_claims_count_as_handoff_claims():
    assert conversation.claims_handoff("已为您转接人工客服，请稍候")
    assert conversation.claims_handoff("已转交客服处理")
    assert not conversation.claims_handoff("您可以联系人工客服继续处理")


def test_status_boilerplate_is_not_a_refusal():
    status = "订单当前状态：已完成。当前连接器未接入快递轨迹，无法确认包裹位置。"
    assert not conversation.cannot_help(status, "帮我查下订单状态，查不到再转人工")
    assert conversation.cannot_help(status, "实时物流轨迹查不到就转人工")
    assert conversation.cannot_help("目前无法开具专票。", "办不了就转人工")


def test_lookup_condition_only_blocks_when_the_lookup_worked():
    found = {"get_order": {"ok": True, "data": {"order_sn": "X"}}}
    failed = {"get_order": {"ok": False, "error": {"code": "UPSTREAM"}}}
    goal = "帮我查下订单状态，查不到再转人工"
    assert conversation.lookup_condition_unmet(goal, found)
    assert not conversation.lookup_condition_unmet(goal, failed)
    assert not conversation.lookup_condition_unmet("实时物流查不到就转人工", found)
    assert not conversation.lookup_condition_unmet("办不了就转人工", found)


def test_ticket_number_outranks_other_results():
    ticket = {"ok": True, "data": {"ticket_ref": "T-1"}}
    status = {"ok": True, "data": {"status": "已完成", "order_sn": "X"}}
    assert "T-1" in agent.grounded_reply(
        "", {"get_order_service_status": status, "create_handoff": ticket}
    )
    assert "T-1" in agent.grounded_reply(
        "",
        {"get_service_request": {"ok": True, "data": {}}, "create_handoff": ticket},
    )


def run_turn(monkeypatch, text, answer):
    with db() as c:
        chat = c.execute(
            "INSERT INTO chat(id,owner,shop,title) VALUES(gen_random_uuid(),'demo1','reference','转人工验收') RETURNING id"
        ).fetchone()["id"]

    async def scripted(messages, schemas):
        return {"role": "assistant", "content": answer}

    monkeypatch.setattr(agent, "completion", scripted)
    job = {"chat": chat, "owner": "demo1", "shop": "reference", "id": uuid4(), "input": text}
    reply = asyncio.run(agent.run(job))
    with db() as c:
        tickets = c.execute(
            "SELECT id FROM ticket WHERE facts->>'case_ref'=%s", (str(chat),)
        ).fetchall()
    return reply, tickets


def test_refusal_on_a_conditional_request_creates_a_real_ticket(monkeypatch):
    reply, tickets = run_turn(
        monkeypatch,
        "想改成上门取件，这边做不到就交给客服跟进",
        "目前无法修改为上门取件。",
    )
    assert len(tickets) == 1
    assert str(tickets[0]["id"]) in reply


def test_met_condition_creates_no_ticket(monkeypatch):
    reply, tickets = run_turn(
        monkeypatch,
        "帮我看看退货政策，查不到再转人工",
        "退货需要在确认收货后 7 天内申请。",
    )
    assert tickets == []
    assert "工单" not in reply


def test_stock_contact_line_does_not_meet_a_condition(monkeypatch):
    reply, tickets = run_turn(
        monkeypatch,
        "想退货，办不了再转人工",
        "可以在确认收货后 7 天内申请。有异常可以联系人工核对。",
    )
    assert tickets == []
    assert "工单" not in reply


def test_handoff_claim_without_a_ticket_is_corrected(monkeypatch):
    reply, tickets = run_turn(monkeypatch, "退货政策是什么", "已为您转接人工客服，请稍候。")
    assert tickets == []
    assert "转接" not in reply and "还没有创建人工工单" in reply
