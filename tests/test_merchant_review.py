import secrets
from uuid import uuid4
import httpx
from aftercare import actions
from aftercare.contracts import Intent
from aftercare.db import scope
from aftercare.dataset import connect
from conftest import fixture_order, signed, invoke


def test_mall_admin_review_visible_to_customer():
    s = scope("demo6", "mall")
    _, item = fixture_order("mall")
    a = actions.prepare(
        s, Intent(order_item_ref=item, reason_code="QUALITY", reason="审核进度验收")
    )
    actions.decide(s, a["action_ref"], a["version"], a["hash"], True)
    receipt = actions.commit(s, a["action_ref"])["application"]
    name = "qa_review_" + uuid4().hex[:14]
    password = secrets.token_urlsafe(25)
    with httpx.Client(
        base_url="http://127.0.0.1:18780", trust_env=False, timeout=12
    ) as admin:
        r = admin.post("/admin/register", json={"username": name, "password": password})
        assert r.is_success and r.json()["code"] == 200
        admin_id = r.json()["data"]["id"]
        with connect() as c, c.cursor() as q:
            q.execute(
                "INSERT INTO ums_admin_role_relation(admin_id,role_id) SELECT %s,id FROM ums_role WHERE name='订单管理员'",
                (admin_id,),
            )
            assert q.rowcount == 1
            c.commit()
        try:
            r = admin.post(
                "/admin/login", json={"username": name, "password": password}
            )
            data = r.json()["data"]
            admin.headers["Authorization"] = data["tokenHead"] + data["token"]
            record = admin.get("/returnApply/" + receipt)
            assert record.json()["data"]["status"] == 0
            change = admin.post(
                "/returnApply/update/status/" + receipt,
                json={
                    "status": 1,
                    "returnAmount": 147,
                    "companyAddressId": 1,
                    "handleMan": "演示订单审核员",
                    "handleNote": "同意退货申请",
                },
            )
            assert change.json()["code"] == 200
            with signed("demo6", "mall") as customer:
                tracked = invoke(
                    customer, "get_after_sales_application", application_ref=receipt
                )
                assert tracked["status"] == "退货中" and tracked["raw_status"] == 1
            print("mall-admin -> customer MCP", receipt, "待商家审核 -> 退货中")
        finally:
            with connect() as c, c.cursor() as q:
                q.execute(
                    "UPDATE ums_admin SET status=0 WHERE id=%s AND username=%s",
                    (admin_id, name),
                )
                q.execute(
                    "DELETE FROM ums_admin_role_relation WHERE admin_id=%s AND role_id=(SELECT id FROM ums_role WHERE name='订单管理员')",
                    (admin_id,),
                )
                c.commit()
