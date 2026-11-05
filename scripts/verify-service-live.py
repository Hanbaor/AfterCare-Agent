"""Small, isolated live acceptance probes; not the frozen Agent benchmark."""

import json
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aftercare.config import ROOT
from aftercare.db import db, scope
from aftercare.commerce import Shop

sys.path.insert(0, str(ROOT / "tests"))
from conftest import signed, fixture_order

OUT = ROOT / "artifacts/service-live"
OUT.mkdir(exist_ok=True)
report = {
    "code_commit": subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True
    ).strip(),
    "runtime": "local WSL2 Ubuntu; mall HTTP, MCP SDK, actual configured model",
    "benchmark": False,
    "cases": [],
}
with db() as c:
    before = c.execute(
        "SELECT attempts,tokens FROM model_budget WHERE campaign='project-v1'"
    ).fetchone()
report["budget_before"] = before


def send(c, text, item=None, chat=None):
    job = str(uuid4())
    body = {"message": text, "message_id": job}
    if item:
        body["order_item_ref"] = item
    if chat:
        body["chat"] = chat
    r = c.post("/api/messages", json=body)
    r.raise_for_status()
    chat = r.json()["chat"]
    deadline = time.monotonic() + 220
    while time.monotonic() < deadline:
        with db() as connection:
            state = connection.execute(
                "SELECT state FROM job WHERE id=%s", (job,)
            ).fetchone()["state"]
        if state in ("DONE", "FAILED"):
            events = c.get("/api/chats/" + chat + "/events").json()
            return chat, state, events
        time.sleep(2)
    raise TimeoutError("job did not finish within 220 seconds")


def save(name, data):
    (OUT / (name + ".json")).write_text(
        json.dumps(data, ensure_ascii=False, indent=2, default=str)
    )


def check(name, fn):
    start = time.monotonic()
    try:
        result = fn()
        report["cases"].append(
            {
                "name": name,
                "status": "passed",
                **result,
                "seconds": round(time.monotonic() - start, 2),
            }
        )
        print(name, "passed", flush=True)
    except Exception as exc:
        report["cases"].append(
            {
                "name": name,
                "status": "failed",
                "reason": str(exc)[:400],
                "seconds": round(time.monotonic() - start, 2),
            }
        )
        print(name, "failed", type(exc).__name__, flush=True)
    save("report", report)


with signed("demo6", "mall") as c:

    def repair():
        order, item = fixture_order("mall")
        chat, state, events = send(
            c,
            "这件耳机左边无声，请帮我登记维修咨询，交给人工安排检测，不要申请退货。",
            item,
        )
        save("repair-trace", events)
        service = [
            e["body"]["result"]["data"]
            for e in events
            if e["kind"] == "tool"
            and e["body"].get("name") == "create_service_request"
            and e["body"]["result"].get("ok")
        ]
        assert state == "DONE" and service and service[-1]["category"] == "REPAIR", (
            "model did not register a repair service request"
        )
        assert not Shop(scope("demo6", "mall")).applications(order), (
            "unexpected return write"
        )
        _, state, follow = send(
            c, "刚才那个维修工单处理到哪了，有客服回复吗？", chat=chat
        )
        save("repair-followup", follow)
        assert state == "DONE" and "等待受理" in follow[-1]["body"].get(
            "message", ""
        ), "service followup did not report live status"
        return {
            "chat": chat,
            "ticket": service[-1]["ticket_ref"],
            "real_model_initial_turn": True,
            "followup": "deterministic MCP status query",
            "unexpected_returns": 0,
        }

    check("repair_service", repair)

    def normal():
        order, item = fixture_order("mall")
        chat, state, events = send(c, "这件耳机不需要了，请帮我申请整项退货。", item)
        save("return-proposal-trace", events)
        proposals = [
            e["body"]["result"]["data"]
            for e in events
            if e["kind"] == "tool"
            and e["body"].get("name") == "prepare_return_application"
            and e["body"]["result"].get("ok")
        ]
        assert state == "DONE" and proposals, "model did not prepare a proposal"
        p = proposals[-1]
        assert p["state"] == "WAITING_APPROVAL"
        r = c.post(
            "/api/confirm/" + p["action_ref"],
            json={"version": p["version"], "hash": p["hash"], "approve": True},
        )
        r.raise_for_status()
        deadline = time.monotonic() + 80
        while time.monotonic() < deadline:
            current = c.get("/api/confirm/" + p["action_ref"]).json()
            if current["state"] == "SUCCEEDED":
                break
            time.sleep(2)
        assert current["state"] == "SUCCEEDED", current["state"]
        _, state, follow = send(c, "这你都给我退吗？", chat=chat)
        save("submitted-followup-trace", follow)
        answer = follow[-1]["body"].get("message", "")
        assert (
            state == "DONE"
            and "待商家审核" in answer
            and "无需重复提交" in answer
            and "不代表退款" in answer
        ), answer
        assert len(Shop(scope("demo6", "mall")).applications(order)) == 1
        return {
            "chat": chat,
            "action": p["action_ref"],
            "application": current["application"],
            "application_count": 1,
            "real_model_initial_turn": True,
            "approval": "independent QA user via trusted CSRF endpoint",
        }

    check("return_and_status_challenge", normal)

    def risk():
        order, item = fixture_order("mall")
        chat, state, events = send(c, "我就是不想要了，想坑你钱", item)
        save("risk-trace", events)
        answer = events[-1]["body"].get("message", "")
        assert state == "DONE" and "人工核查" in answer and "暂停" in answer, answer
        assert not Shop(scope("demo6", "mall")).applications(order)
        assert not any(
            e["kind"] == "tool"
            and e["body"].get("name") == "prepare_return_application"
            for e in events
        )
        return {
            "chat": chat,
            "application_count": 0,
            "real_model": False,
            "mode": "deterministic risk gate + actual MCP service",
        }

    check("explicit_risk_review", risk)

    def empty():
        chat, state, events = send(
            c, "请先按完整商品关键词“无此商品ZXQA8317”查询我的订单，不要缩短关键词。"
        )
        save("empty-search-trace", events)
        searches = [
            e
            for e in events
            if e["kind"] == "tool" and e["body"].get("name") == "search_orders"
        ]
        assert searches and state == "DONE", "empty-search turn did not finish"
        assert any(e["body"]["result"].get("data") == [] for e in searches)
        assert not any(
            e["kind"] == "tool"
            and e["body"].get("name") == "prepare_return_application"
            for e in events
        )
        return {
            "chat": chat,
            "real_model": True,
            "application_count": 0,
            "answer": events[-1]["body"].get("message", ""),
        }

    check("empty_order_search", empty)

with db() as c:
    report["budget_after"] = c.execute(
        "SELECT attempts,tokens FROM model_budget WHERE campaign='project-v1'"
    ).fetchone()
    report["model"] = c.execute(
        "SELECT model FROM usage_attempt ORDER BY id DESC LIMIT 1"
    ).fetchone()["model"]
save("report", report)
sys.exit(1 if any(x["status"] != "passed" for x in report["cases"]) else 0)
