"""Offline unit tests for the modularized LangGraph agent components."""

import time
from types import SimpleNamespace

import pytest
from langgraph.graph import END

from aftercare import agent, agent_grounding, agent_llm, agent_loop


def test_agent_reexports_backwards_compatible_api():
    for attr in (
        "SYSTEM",
        "ModelContextLimit",
        "ModelRateLimited",
        "RunContext",
        "State",
        "build_graph",
        "compact_evidence",
        "completion",
        "db",
        "grounded_reply",
        "httpx",
        "model_task",
        "provider_delay",
        "published",
        "run",
        "system_context",
    ):
        assert hasattr(agent, attr), f"missing re-export: {attr}"
    assert agent.model_task is agent_llm.model_task
    assert agent.ModelRateLimited is agent_llm.ModelRateLimited


def test_provider_delay_bounds_and_invalid_headers():
    assert agent_llm.provider_delay(None) == 60
    assert agent_llm.provider_delay("15") == 60
    assert agent_llm.provider_delay("180") == 180
    assert agent_llm.provider_delay("not-a-date") == 60


def test_grounded_reply_blocks_unverified_urls_and_distinguishes_receipt_from_refund():
    blocked = agent_grounding.grounded_reply(
        "请点击 https://fake.example/confirm 确认",
        {
            "search_orders": {
                "ok": True,
                "data": [{"order_sn": "AC900100", "status": "已完成"}],
            },
            "get_shop_capabilities": {"ok": True, "data": {}},
        },
    )
    assert "https://" not in blocked
    assert "AC900100" in blocked

    receipt = agent_grounding.grounded_reply(
        "已退款",
        {
            "commit_return_application": {
                "ok": True,
                "data": {"state": "SUCCEEDED", "application": "700110"},
            },
            "get_after_sales_application": {
                "ok": True,
                "data": {"status": "待商家审核"},
            },
        },
    )
    assert "700110" in receipt
    assert "待商家审核" in receipt
    assert "不是退款到账通知" in receipt


def test_grounded_reply_prioritizes_opened_ticket_number():
    reply = agent_grounding.grounded_reply(
        "普通说明",
        {
            "create_handoff": {"ok": True, "data": {"ticket_ref": "T-9001"}},
            "search_orders": {"ok": True, "data": []},
        },
    )
    assert "T-9001" in reply


def test_route_handles_grounding_tools_end_and_budget():
    ctx = SimpleNamespace(start=time.monotonic())
    assert agent_loop.route(ctx, {"needs_grounding": True, "calls": [], "decisions": 1}) == "decision"
    assert agent_loop.route(ctx, {"needs_grounding": False, "calls": [], "decisions": 1}) == END
    assert (
        agent_loop.route(
            ctx,
            {"needs_grounding": False, "calls": [{"id": "1"}], "decisions": 2},
        )
        == "tools"
    )
    with pytest.raises(ValueError, match="预算"):
        agent_loop.route(
            ctx,
            {"needs_grounding": False, "calls": [{"id": "1"}], "decisions": 8},
        )
