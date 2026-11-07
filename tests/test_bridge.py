from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4
import httpx
from aftercare.commerce import Shop
from aftercare.dataset import connect
from aftercare.db import scope
from conftest import fixture_order


def payload(shop, item, op=None):
    q = shop.quote(item).model_dump(mode="json")
    return {
        **{
            k: q[k]
            for k in (
                "order_item_ref",
                "title",
                "sku",
                "quantity",
                "amount_cents",
                "rule_version",
                "category_ref",
                "policy_date",
            )
        },
        "operation_id": str(op or uuid4()),
        "deadline": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
        "reason": "整项质量问题",
        "reason_code": "QUALITY",
    }


def post(shop, p):
    return httpx.post(shop.url + "/returns", headers=shop.headers, json=p, timeout=20)


def test_bridge_operation_conflict_and_competing_keys():
    shop = Shop(scope("demo6", "mall"))
    order, item = fixture_order("mall")
    p = payload(shop, item)
    other = {**p, "operation_id": str(uuid4())}
    with ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(lambda body: post(shop, body).json(), [p, other]))
    assert {next(iter(r)) for r in answers} == {"application_ref", "error"}
    winner = 0 if "application_ref" in answers[0] else 1
    body = [p, other][winner]
    assert answers[1 - winner] == {"error": "ALREADY_EXISTS"}
    assert post(shop, body).json() == answers[winner]
    assert post(shop, {**body, "reason": "内容不同"}).json() == {
        "error": "PAYLOAD_CONFLICT"
    }


def test_mysql_transaction_rolls_back_all_writes():
    shop = Shop(scope("demo6", "mall"))
    order, item = fixture_order("mall")
    p = payload(shop, item)
    # Test-only check constraint targets just this operation UUID in the dedicated test database.
    name = "qa_abort_" + uuid4().hex
    with connect() as c, c.cursor() as q:
        q.execute(
            f"ALTER TABLE ai_return_operation ADD CONSTRAINT {name} CHECK (operation_id <> %s)",
            (p["operation_id"],),
        )
        try:
            assert post(shop, p).status_code >= 500
            for table, col, id in [
                ("oms_order_return_apply", "order_id", order),
                ("ai_return_item_link", "order_item_id", item),
                ("ai_return_operation", "operation_id", p["operation_id"]),
            ]:
                q.execute(f"SELECT COUNT(*) FROM {table} WHERE {col}=%s", (id,))
                assert q.fetchone()[0] == 0
        finally:
            q.execute("ALTER TABLE ai_return_operation DROP CHECK " + name)


def test_disabled_native_paths_and_binding():
    shop = Shop(scope("demo6", "mall"))
    r = httpx.get(shop.url + "/me", headers={"X-Member": "81006"})
    assert r.status_code == 401
    for path, method in [
        ("/order/detail/900101", "GET"),
        ("/returnApply/create", "POST"),
    ]:
        r = httpx.request(
            method,
            "http://127.0.0.1:18785" + path,
            json={} if method == "POST" else None,
        )
        assert r.status_code in (401, 403, 404) or r.json().get("code") in (401, 403)


def test_stale_business_facts():
    shop = Shop(scope("demo6", "mall"))
    order, item = fixture_order("mall")
    p = payload(shop, item)
    with connect() as c, c.cursor() as q:
        q.execute("UPDATE oms_order_item SET real_amount=45 WHERE id=%s", (item,))
        c.commit()
    assert post(shop, p).json() == {"error": "PROPOSAL_STALE"}
    p = payload(shop, item)
    p["deadline"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    assert post(shop, p).json() == {"error": "APPROVAL_EXPIRED"}
