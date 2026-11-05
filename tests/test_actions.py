from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from aftercare import actions
from aftercare.commerce import Shop
from aftercare.contracts import Intent, BusinessError
from aftercare.db import db, scope
from aftercare.dataset import connect
from conftest import fixture_order, invoke, signed


def test_guard_survives_uncertain_submission():
    order, item = fixture_order("mall")
    s = scope("demo6", "mall")
    intent = Intent(order_item_ref=item, reason_code="QUALITY", reason="音量键失灵")
    a = actions.prepare(s, intent)
    actions.decide(s, a["action_ref"], a["version"], a["hash"], True)
    with db() as c:
        c.execute(
            "UPDATE action SET state='SUBMITTING',lease=now()+interval '1 minute' WHERE id=%s",
            (a["action_ref"],),
        )
    # Another session edits the reason while the earlier host owns the write.
    modified = intent.model_copy(update={"reason": "另一会话重新描述"})
    assert actions.prepare(s, modified)["action_ref"] == a["action_ref"]
    assert actions.commit(s, a["action_ref"])["state"] == "SUBMITTING"
    with db() as c:
        c.execute(
            "UPDATE action SET state='UNKNOWN',lease=now()+interval '1 minute' WHERE id=%s",
            (a["action_ref"],),
        )
    assert actions.prepare(s, modified)["state"] == "UNKNOWN"
    # Simulate recovery from a persisted claim with no outgoing request.
    done = actions.commit(s, a["action_ref"])
    assert done["state"] == "SUCCEEDED"
    assert len(Shop(s).applications(order)) == 1


def test_recover_after_approval_deadline():
    order, item = fixture_order("mall")
    s = scope("demo6", "mall")
    a = actions.prepare(
        s, Intent(order_item_ref=item, reason_code="QUALITY", reason="故障")
    )
    actions.decide(s, a["action_ref"], a["version"], a["hash"], True)
    with db() as c:
        r = actions.owned(c, s, a["action_ref"], True)
        c.execute(
            "UPDATE action SET state='SUBMITTING',lease=now()+interval '1 minute' WHERE id=%s",
            (r["id"],),
        )
    receipt = Shop(s).submit(r)
    with db() as c:
        c.execute(
            "UPDATE action SET state='UNKNOWN',expires=now()-interval '1 second',lease=now()+interval '1 minute' WHERE id=%s",
            (r["id"],),
        )
    assert actions.commit(s, r["id"])["application"] == receipt
    assert len(Shop(s).applications(order)) == 1


def test_approved_draft_edit_races_with_submit():
    order, item = fixture_order("mall")
    s = scope("demo6", "mall")
    intent = Intent(order_item_ref=item, reason_code="OTHER", reason="右侧无声")
    a = actions.prepare(s, intent)
    actions.decide(s, a["action_ref"], a["version"], a["hash"], True)

    def edit():
        try:
            return actions.prepare(
                s, intent.model_copy(update={"reason": "另一份描述"})
            )["state"]
        except BusinessError as exc:
            return exc.code

    def submit():
        try:
            return actions.commit(s, a["action_ref"])["state"]
        except BusinessError as exc:
            return exc.code

    with ThreadPoolExecutor(2) as pool:
        edit_job = pool.submit(edit)
        submit_job = pool.submit(submit)
        e, w = edit_job.result(), submit_job.result()
    records = Shop(s).applications(order)
    if e == "WAITING_APPROVAL":
        assert w == "PROPOSAL_STALE" and not records
    else:
        assert (
            w == "SUCCEEDED"
            and e in {"SUBMITTING", "ALREADY_EXISTS"}
            and len(records) == 1
        )


def test_rule_changes_before_commit():
    _, item = fixture_order("mall")
    sku = "QA-" + uuid4().hex
    with connect() as c, c.cursor() as q:
        q.execute(
            "UPDATE oms_order_item SET product_sku_code=%s WHERE id=%s", (sku, item)
        )
        c.commit()
    s = scope("demo6", "mall")
    p = actions.prepare(
        s, Intent(order_item_ref=item, reason_code="OTHER", reason="核验规则")
    )
    actions.decide(s, p["action_ref"], p["version"], p["hash"], True)
    with connect() as c, c.cursor() as q:
        q.execute("INSERT INTO ai_return_rule VALUES(%s,'demo-v2',5)", (sku,))
        c.commit()
    assert actions.commit(s, p["action_ref"])["state"] == "REJECTED"
    assert not Shop(s).applications(p["proposal"]["order_ref"])


def test_role_scoped_handoff_and_store():
    order, item = fixture_order("reference")
    with (
        signed("demo6", "reference") as ref,
        signed("demo6", "mall") as mall,
        signed("operator", "mall") as op,
    ):
        p = invoke(
            ref,
            "prepare_return_application",
            order_item_ref=item,
            reason_code="OTHER",
            reason="售后核对",
        )
        assert mall.get("/api/confirm/" + p["action_ref"]).status_code == 404
        t = invoke(
            ref, "create_handoff", case_ref=p["action_ref"], issue="需要核验购买数量"
        )
        assert (
            mall.post(
                "/api/ops/tickets/" + t["ticket_ref"],
                json={"status": "RESOLVED", "note": "x"},
            ).status_code
            == 403
        )
        assert mall.get("/api/tickets/" + t["ticket_ref"]).status_code == 404
        assert ref.get("/api/tickets/" + t["ticket_ref"]).json()["status"] == "OPEN"
        assert (
            op.post(
                "/api/ops/tickets/" + t["ticket_ref"],
                json={"status": "RESOLVED", "note": "无版本的旧入口"},
            ).status_code
            == 409
        )
        detail = op.get("/api/ops/ticket/" + t["ticket_ref"]).json()
        assert op.post(
            "/api/ops/ticket/" + t["ticket_ref"],
            json={
                "version": detail["version"],
                "status": "RESOLVED",
                "note": "已核验",
                "response": "信息已经核验，请顾客仍在可信确认页核对后批准。",
                "message_id": str(uuid4()),
            },
        ).is_success
        assert (
            ref.get("/api/confirm/" + p["action_ref"]).json()["state"]
            == "WAITING_APPROVAL"
        )
