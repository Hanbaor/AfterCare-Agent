from contextlib import contextmanager
import json
from uuid import uuid4
import httpx
import pytest
from aftercare.config import ROOT
from aftercare.dataset import connect
from aftercare.reference import store

ORIGIN = "http://localhost:8780"


@contextmanager
def signed(name, shop):
    c = httpx.Client(base_url=ORIGIN, timeout=60, trust_env=False)
    passwords = json.loads((ROOT / ".runtime/accounts.json").read_text())
    r = c.post(
        "/api/login", json={"name": name, "password": passwords[name], "shop": shop}
    )
    assert r.status_code == 200
    c.headers["X-CSRF"] = c.get("/api/me").json()["csrf"]
    try:
        yield c
    finally:
        c.close()


def invoke(c, name, **kw):
    r = c.post("/api/tools/" + name, json=kw)
    assert r.status_code == 200, (name, r.text)
    return r.json()


def fixture_order(shop):
    # QA records live outside the AC seed namespace. Never reset user or demo orders.
    n = 10**10 + uuid4().int % 10**12
    sn = f"QA{n}"
    if shop == "reference":
        with store() as c:
            c.execute(
                "INSERT INTO purchase VALUES(?,?,'2026-11-03 04:00:00','received')",
                (sn, "client-6"),
            )
            c.execute(
                "INSERT INTO line VALUES(?,?,?,?,3,4900)",
                (f"L-{n}", sn, "验收耳机", "QA-BLUE"),
            )
        return sn, f"L-{n}"
    with connect() as c, c.cursor() as cur:
        cur.execute(
            """INSERT INTO oms_order(id,order_sn,member_id,status,confirm_status,receive_time,delete_status,receiver_name,receiver_phone,create_time)
        VALUES(%s,%s,81006,3,1,'2026-11-03 04:00:00',0,'QA','00000000000','2026-11-03 04:00:00')""",
            (n, sn),
        )
        cur.execute(
            "INSERT INTO oms_order_item(id,order_id,order_sn,product_id,product_name,product_sku_code,product_quantity,product_price,real_amount) VALUES(%s,%s,%s,83000,'验收耳机','QA-BLUE',3,50,49)",
            (n, n, sn),
        )
        c.commit()
    return str(n), str(n)


@pytest.fixture(params=["reference", "mall"])
def case(request):
    shop = request.param
    order, item = fixture_order(shop)
    with signed("demo6", shop) as a, signed("demo2", shop) as b:
        yield shop, order, item, a, b


@pytest.fixture(autouse=True)
def prohibit_paid_model_in_engineering_tests(monkeypatch, request):
    """Live campaigns run as separate scripts; engineering decisions must be explicit replays."""
    if request.node.get_closest_marker("mock_provider"):
        return
    from aftercare import agent

    async def forbidden(*args, **kwargs):
        raise AssertionError(
            "Engineering tests must not call a real model; use an explicit scripted decision or the separate paid evaluation runner"
        )

    monkeypatch.setattr(agent, "completion", forbidden)
