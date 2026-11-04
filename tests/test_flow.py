from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from aftercare.db import db
from aftercare.dataset import connect
from conftest import invoke, signed


def test_return_and_scope(case):
    shop, order, item, a, b = case
    r = invoke(a, "get_order", order_ref=order)
    assert r["items"][0]["order_item_ref"] == item
    assert b.post("/api/tools/get_order", json={"order_ref": order}).status_code == 409
    assert (
        invoke(a, "check_return_eligibility", order_item_ref=item)["amount_cents"]
        == 14700
    )
    kw = dict(order_item_ref=item, reason_code="QUALITY", reason="右侧无声")
    p = invoke(a, "prepare_return_application", **kw)
    assert (
        invoke(a, "prepare_return_application", **kw)["action_ref"] == p["action_ref"]
    )
    ref = p["action_ref"]
    assert b.get("/api/confirm/" + ref).status_code == 404
    assert (
        a.post("/api/tools/commit_return_application", json={"action_ref": ref}).json()[
            "code"
        ]
        == "APPROVAL_REQUIRED"
    )
    decision = {"version": p["version"], "hash": p["hash"], "approve": True}
    assert (
        a.post(
            "/api/confirm/" + ref, headers={"X-CSRF": "wrong"}, json=decision
        ).status_code
        == 403
    )
    assert b.post("/api/confirm/" + ref, json=decision).status_code == 404
    assert a.post("/api/confirm/" + ref, json=decision).json()["state"] == "APPROVED"
    kw["reason"] = "耳机右侧无声，已更换音源"
    p2 = invoke(a, "prepare_return_application", **kw)
    assert p2["version"] == p["version"] + 1
    assert a.get("/api/confirm/" + ref).json()["state"] == "SUPERSEDED"
    ref = p2["action_ref"]
    assert (
        a.post(
            "/api/confirm/" + ref,
            json={"version": p2["version"], "hash": p2["hash"], "approve": True},
        ).json()["state"]
        == "APPROVED"
    )
    with ThreadPoolExecutor(2) as pool:
        result = list(
            pool.map(
                lambda _: invoke(a, "commit_return_application", action_ref=ref),
                range(2),
            )
        )
    assert all(r["state"] in ("SUCCEEDED", "SUBMITTING") for r in result), result
    done = invoke(a, "commit_return_application", action_ref=ref)
    receipt = invoke(
        a, "get_after_sales_application", application_ref=done["application"]
    )
    assert receipt["status"] == "待商家审核" and receipt["amount_cents"] == 14700
    assert (
        b.post(
            "/api/tools/get_after_sales_application",
            json={"application_ref": done["application"]},
        ).status_code
        == 409
    )
    assert len(invoke(a, "list_after_sales", order_ref=order)["applications"]) == 1
    assert (
        a.post("/api/tools/prepare_return_application", json=kw).json()["code"]
        == "ALREADY_EXISTS"
    )
    if shop == "mall":
        with connect() as c, c.cursor() as q:
            q.execute(
                "SELECT a.id,l.quantity FROM oms_order_return_apply a JOIN ai_return_item_link l ON l.application_id=a.id JOIN ai_return_operation o ON o.application_id=a.id WHERE o.operation_id=%s",
                (ref,),
            )
            assert q.fetchall() == ((int(done["application"]), 3),)
    print(
        shop, ref, done["application"], "database amount cents", receipt["amount_cents"]
    )


def test_expired_first_execution(case):
    shop, order, item, a, b = case
    p = invoke(
        a,
        "prepare_return_application",
        order_item_ref=item,
        reason_code="QUALITY",
        reason="故障",
    )
    ref = p["action_ref"]
    assert a.post(
        "/api/confirm/" + ref,
        json={"version": p["version"], "hash": p["hash"], "approve": True},
    ).is_success
    with db() as c:
        c.execute(
            "UPDATE action SET expires=now()-interval '1 second' WHERE id=%s", (ref,)
        )
    assert (
        a.post("/api/tools/commit_return_application", json={"action_ref": ref}).json()[
            "code"
        ]
        == "APPROVAL_EXPIRED"
    )
    assert not invoke(a, "list_after_sales", order_ref=order)["applications"]


def test_customer_session_guards():
    with signed("demo6", "mall") as a, signed("demo2", "mall") as b:
        with db() as conn:
            chat = str(
                conn.execute(
                    "INSERT INTO chat(id,owner,shop,title) VALUES(gen_random_uuid(),'demo6','mall','权限测试') RETURNING id"
                ).fetchone()["id"]
            )
        assert (
            b.post(
                "/api/messages",
                json={
                    "chat": chat,
                    "message": "无权限读取",
                    "message_id": str(uuid4()),
                },
            ).status_code
            == 404
        )
        assert b.get(f"/api/chats/{chat}/events").status_code == 404
        assert b.get(f"/api/chats/{chat}/events?stream=true").status_code == 404
        assert a.get("/api/ops/events").status_code == 403
        assert a.post("/api/logout", json={}).is_success
        assert a.get("/api/me").status_code == 401
    with signed("unbound", "mall") as c:
        assert c.post("/api/tools/search_orders", json={}).json()["code"] == "UNBOUND"
