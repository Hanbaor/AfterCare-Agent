"""One real model-backed, read-only after-sales consultation through the live worker."""

import json
import time
from uuid import uuid4
import httpx

from aftercare.config import ROOT, required
from aftercare.db import db

expected = "Qwen/Qwen3.5-4B"
assert required("LLM_MODEL") == expected, "Refuse to run against an unexpected model"
origin = "http://localhost:8780"
report = {
    "status": "running",
    "expected_model": expected,
    "type": "actual worker + model + MCP + local mall; simulated purchase, no return submission",
}
with httpx.Client(base_url=origin, trust_env=False, timeout=30) as c:
    c.post(
        "/api/shopping/experience", headers={"Origin": origin}, json={}
    ).raise_for_status()
    me = c.get("/api/me").raise_for_status().json()
    c.headers["X-CSRF"] = me["csrf"]
    c.post(
        "/api/shopping/cart", json={"sku": "AC-SKU-18", "previous": 0, "quantity": 1}
    ).raise_for_status()
    cart = c.get("/api/shopping/cart").raise_for_status().json()
    order = (
        c.post(
            "/api/shopping/checkout",
            json={"operation": str(uuid4()), "version": cart["version"]},
        )
        .raise_for_status()
        .json()
    )
    c.post("/api/shopping/pickup/" + order["order_ref"], json={}).raise_for_status()
    owned = (
        c.post("/api/tools/get_order", json={"order_ref": order["order_ref"]})
        .raise_for_status()
        .json()
    )
    item = owned["items"][0]["order_item_ref"]
    job = str(uuid4())
    chat = (
        c.post(
            "/api/messages",
            json={
                "message_id": job,
                "order_item_ref": item,
                "message": "这件商品能退吗？只核对条件，不要生成申请。",
            },
        )
        .raise_for_status()
        .json()["chat"]
    )
    report.update(chat=chat, job=job, order=order["order_ref"], item=item)
    deadline = time.monotonic() + 190
    events = []
    while time.monotonic() < deadline:
        events = c.get("/api/chats/" + chat + "/events").raise_for_status().json()
        answer = next(
            (
                e["body"]
                for e in events
                if e["kind"] == "assistant" and e["body"].get("job_id") == job
            ),
            None,
        )
        if answer:
            break
        time.sleep(1)
    else:
        answer = {"status": "not_run", "message": "worker deadline exceeded"}
    with db() as sql:
        usage = sql.execute(
            "SELECT model,outcome,tokens,estimated FROM usage_attempt WHERE task=%s ORDER BY attempt_at",
            (chat,),
        ).fetchall()
        actions = sql.execute(
            "SELECT count(*) n FROM action WHERE owner=%s", (me["owner"],)
        ).fetchone()["n"]
    tools = [e["body"]["name"] for e in events if e["kind"] == "tool"]
    report.update(answer=answer, usage=usage, new_return_proposals=actions, tools=tools)
    report["status"] = (
        "passed"
        if answer["status"] == "DONE"
        and actions == 0
        and usage
        and all(u["model"] == expected and u["outcome"] == "RECEIVED" for u in usage)
        and {"check_return_eligibility", "search_after_sales_policy"} <= set(tools)
        else "failed"
    )
    (ROOT / "artifacts/model-context/qwen35-worker-trace.json").write_text(
        json.dumps(events, ensure_ascii=False, indent=2)
    )
(ROOT / "artifacts/model-context/qwen35-worker.json").write_text(
    json.dumps(report, ensure_ascii=False, default=str, indent=2)
)
print(json.dumps(report, ensure_ascii=False, default=str))
