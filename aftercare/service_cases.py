"""Durable service requests. These records never imply merchant approval or a payment."""

from typing import Literal
from uuid import uuid4

from psycopg.types.json import Jsonb

from .commerce import Shop
from .contracts import BusinessError
from .db import db, emit

Category = Literal[
    "GENERAL",
    "ORDER",
    "DELIVERY",
    "EXCHANGE",
    "REPAIR",
    "INVOICE",
    "COMPLAINT",
    "RETURN_REVIEW",
]
CATEGORIES = {
    "GENERAL": ("人工咨询", "补充问题与已核实信息，由客服继续跟进"),
    "ORDER": ("订单问题", "核对订单、商品或领取问题"),
    "DELIVERY": ("配送咨询", "交由客服核查配送；当前未接入快递实时轨迹"),
    "EXCHANGE": ("换货咨询", "登记商品与换货诉求，由客服核实可办条件和库存"),
    "REPAIR": ("维修咨询", "登记故障和使用情况，由客服确认检测、费用与处理方式"),
    "INVOICE": ("发票咨询", "登记开票诉求，由客服核实；当前不自动开具发票"),
    "COMPLAINT": ("投诉反馈", "保留问题描述、处理回复和跟进记录"),
    "RETURN_REVIEW": ("退货人工核查", "核实退货原因及商品情况；不代表拒绝或批准退款"),
}


def detail(c, ref, owner=None, shop=None, lock=False):
    row = c.execute(
        "SELECT * FROM ticket WHERE id=%s AND (%s::text IS NULL OR owner=%s) AND (%s::text IS NULL OR shop=%s)"
        + (" FOR UPDATE" if lock else ""),
        (ref, owner, owner, shop, shop),
    ).fetchone()
    if not row:
        raise BusinessError("NOT_FOUND", "未找到本人工单")
    return row


def message_page(c, ref, before=None, limit=50):
    if (
        not 1 <= limit <= 100
        or before is not None
        and not 1 <= before <= 9223372036854775807
    ):
        raise BusinessError("INVALID_ARGUMENT", "请核对消息分页条件")
    rows = c.execute(
        "SELECT id,role,body,created FROM ticket_message WHERE ticket=%s AND (%s::bigint IS NULL OR id<%s) ORDER BY id DESC LIMIT %s",
        (ref, before, before, limit + 1),
    ).fetchall()
    more = len(rows) > limit
    visible = rows[:limit]
    return {
        "items": [{**r, "id": str(r["id"])} for r in reversed(visible)],
        "next_before": str(visible[-1]["id"]) if more else None,
    }


def messages(s, ref, before=None, limit=50):
    with db() as c:
        detail(c, ref, s.owner if s else None, s.shop if s else None)
        return message_page(c, ref, before, limit)


def public(c, row, internal=False):
    from .attachments import metadata

    window = message_page(c, row["id"])
    messages = window["items"]
    latest = c.execute(
        "SELECT id,role,body,created FROM ticket_message WHERE ticket=%s AND role='operator' ORDER BY id DESC LIMIT 1",
        (row["id"],),
    ).fetchone()
    if latest:
        latest = {**latest, "id": str(latest["id"])}
    result = {
        k: row[k]
        for k in (
            "id",
            "subject",
            "status",
            "category",
            "version",
            "created",
            "updated",
            "review_decision",
        )
    }
    result.update(
        ticket_ref=str(row["id"]),
        messages=messages,
        messages_before=window["next_before"],
        latest_operator_message=latest,
        item=row["item"],
    )
    # Only the verified product summary is customer-facing, not operator notes or raw snapshots.
    result["product"] = row["facts"].get("product")
    result["attachments"] = metadata(c, row["id"])
    if row["category"] == "RETURN_REVIEW":
        context = (
            c.execute(
                "SELECT state,application FROM action WHERE owner=%s AND shop=%s AND item=%s ORDER BY version DESC LIMIT 1",
                (row["owner"], row["shop"], row["item"]),
            ).fetchone()
            or {}
        )
        result["review_context"] = context
        result["review_message"] = review_message(context)
    if internal:
        result.update(
            facts=row["facts"], owner=row["owner"], shop=row["shop"], note=row["note"]
        )
    return result


def create(s, category, description, item=None, case_ref=None, facts=None, c=None):
    if category not in CATEGORIES or not description.strip() or len(description) > 1500:
        raise BusinessError(
            "INVALID_ARGUMENT", "请选择服务类型，并填写 1–1500 字的问题说明"
        )
    if c is None:
        # Ownership is checked at the business service even when the item cannot be returned.
        product = Shop(s).quote(item).model_dump(mode="json") if item else None
        with db() as connection:
            return create(
                s,
                category,
                description,
                item,
                case_ref,
                {**(facts or {}), "product": product},
                connection,
            )
    if category == "RETURN_REVIEW" and item:
        identity = (s.shop, s.member, item)
        c.execute("INSERT INTO guard VALUES(%s,%s,%s) ON CONFLICT DO NOTHING", identity)
        c.execute(
            "SELECT 1 FROM guard WHERE shop=%s AND member=%s AND item=%s FOR UPDATE",
            identity,
        )
        # Only unsubmitted proposals are invalidated; uncertain writes must still reconcile.
        c.execute(
            "UPDATE action SET state='SUPERSEDED' WHERE shop=%s AND member=%s AND item=%s AND state IN ('WAITING_APPROVAL','APPROVED')",
            identity,
        )
    key = f"{s.owner}/{s.shop}/{category}/{item or case_ref or ''}"
    c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (key,))
    prior = c.execute(
        """SELECT * FROM ticket WHERE owner=%s AND shop=%s AND category=%s
        AND item IS NOT DISTINCT FROM %s AND status IN ('OPEN','IN_PROGRESS')
        AND (EXISTS (SELECT 1 FROM ticket_message m WHERE m.ticket=ticket.id AND m.role='customer' AND m.body=%s) OR (%s='RETURN_REVIEW' AND item IS NOT NULL))
        ORDER BY created DESC LIMIT 1 FOR UPDATE""",
        (s.owner, s.shop, category, item, description, category),
    ).fetchone()
    if prior:
        if category == "RETURN_REVIEW" and prior["review_decision"] != "PENDING":
            c.execute(
                "UPDATE ticket SET review_decision='PENDING',status='OPEN',version=version+1,updated=now() WHERE id=%s",
                (prior["id"],),
            )
            c.execute(
                "INSERT INTO ticket_message(ticket,message_key,author,role,body) VALUES(%s,%s,%s,'customer',%s)",
                (prior["id"], uuid4(), s.owner, description),
            )
            prior = detail(c, prior["id"])
        return public(c, prior)
    payload = {**(facts or {}), **({"case_ref": str(case_ref)} if case_ref else {})}
    row = c.execute(
        """INSERT INTO ticket(id,owner,shop,category,item,subject,facts,review_decision)
        VALUES(%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
        (
            uuid4(),
            s.owner,
            s.shop,
            category,
            item,
            description[:300],
            Jsonb(payload),
            "PENDING" if category == "RETURN_REVIEW" else None,
        ),
    ).fetchone()
    c.execute(
        "INSERT INTO ticket_message(ticket,message_key,author,role,body) VALUES(%s,%s,%s,'customer',%s)",
        (row["id"], uuid4(), s.owner, description),
    )
    emit(c, s, "service_request", {"ticket_ref": str(row["id"]), "category": category})
    return public(c, row)


def listing(s):
    with db() as c:
        return c.execute(
            """SELECT id,subject,status,category,version,created,updated,review_decision,item
            FROM ticket WHERE owner=%s AND shop=%s ORDER BY updated DESC LIMIT 100""",
            (s.owner, s.shop),
        ).fetchall()


def get(s, ref):
    with db() as c:
        return public(c, detail(c, ref, s.owner, s.shop))


def updates(s, ref, version):
    with db() as c:
        row = c.execute(
            "SELECT version FROM ticket WHERE id=%s AND owner=%s AND shop=%s",
            (ref, s.owner, s.shop),
        ).fetchone()
        if not row:
            raise BusinessError("NOT_FOUND", "未找到本人工单")
        if row["version"] == version:
            return {"changed": False, "version": row["version"]}
        return {"changed": True, "ticket": public(c, detail(c, ref, s.owner, s.shop))}


def review_hold(c, s, item):
    return c.execute(
        """SELECT * FROM ticket WHERE owner=%s AND shop=%s AND item=%s AND category='RETURN_REVIEW'
        AND review_decision IN ('PENDING','DECLINE') ORDER BY created DESC LIMIT 1""",
        (s.owner, s.shop, item),
    ).fetchone()


def review_message(context):
    if context.get("state") == "SUCCEEDED":
        return "原退货申请已经登记，不会在这里自动撤销。新增原因已交人工核查，请在服务记录补充商品情况；申请登记不代表退款获批或到账。"
    if context.get("state") in ("SUBMITTING", "UNKNOWN", "NEEDS_REVIEW"):
        return "原行动的提交结果仍需核对，不能断言尚未提交。已登记人工核查，请勿重复申请，并在服务记录补充情况。"
    return "这段原因需要人工核实，已暂停自动生成和提交新的退货申请。请在服务记录补充商品实际情况；人工核查不代表拒绝或批准退款。"


def review_result(row, c):
    if "review_message" not in row:
        row = public(c, row)
    return {
        "state": "HUMAN_REVIEW",
        "ticket_ref": str(row["id"]),
        "message": row["review_message"],
    }


def reply(s, ref, message, message_key):
    with db() as c:
        row = detail(c, ref, s.owner, s.shop, True)
        old = c.execute(
            "SELECT body FROM ticket_message WHERE ticket=%s AND message_key=%s",
            (ref, message_key),
        ).fetchone()
        if old:
            if old["body"] != message:
                raise BusinessError("PAYLOAD_CONFLICT", "同一消息标识不能用于不同内容")
            return public(c, row)
        c.execute(
            "INSERT INTO ticket_message(ticket,message_key,author,role,body) VALUES(%s,%s,%s,'customer',%s)",
            (ref, message_key, s.owner, message),
        )
        # A customer's follow-up reopens a closed case, without changing the review decision.
        c.execute(
            "UPDATE ticket SET status=CASE WHEN status='RESOLVED' THEN 'OPEN' ELSE status END,version=version+1,updated=now() WHERE id=%s",
            (ref,),
        )
        return public(c, detail(c, ref, s.owner, s.shop))


def update(
    ref,
    operator,
    expected_version,
    status,
    note,
    response,
    message_key,
    review_decision=None,
):
    with db() as c:
        row = detail(c, ref, lock=True)
        payload = {
            "version": expected_version,
            "status": status,
            "note": note,
            "response": response,
            "review_decision": review_decision,
        }
        prior = c.execute(
            "SELECT actor,payload FROM ticket_command WHERE ticket=%s AND command_key=%s",
            (ref, message_key),
        ).fetchone()
        if prior:
            if prior["actor"] != operator or prior["payload"] != payload:
                raise BusinessError(
                    "PAYLOAD_CONFLICT", "同一操作标识不能用于不同的处理内容"
                )
            return public(c, row, True)
        if row["version"] != expected_version:
            raise BusinessError(
                "VERSION_CONFLICT", "工单已有新消息或被其他客服更新，请刷新后核对"
            )
        if status == "RESOLVED" and not response.strip():
            raise BusinessError("REPLY_REQUIRED", "结束处理前请填写顾客可见的处理结果")
        if review_decision and row["category"] != "RETURN_REVIEW":
            raise BusinessError("INVALID_ARGUMENT", "此工单不是退货核查")
        if review_decision in ("ALLOW", "DECLINE") and not response.strip():
            raise BusinessError("REPLY_REQUIRED", "请说明核查依据与处理结果")
        if (
            row["category"] == "RETURN_REVIEW"
            and status == "RESOLVED"
            and (review_decision or row["review_decision"]) == "PENDING"
        ):
            raise BusinessError("REVIEW_REQUIRED", "请先记录人工核查结论")
        c.execute(
            "INSERT INTO ticket_command(ticket,command_key,actor,payload) VALUES(%s,%s,%s,%s)",
            (ref, message_key, operator, Jsonb(payload)),
        )
        c.execute(
            """UPDATE ticket SET status=%s,note=%s,review_decision=coalesce(%s,review_decision),
            version=version+1,updated=now() WHERE id=%s""",
            (status, note, review_decision, ref),
        )
        if response.strip():
            c.execute(
                "INSERT INTO ticket_message(ticket,message_key,author,role,body) VALUES(%s,%s,%s,'operator',%s)",
                (ref, message_key, operator, response),
            )
        c.execute(
            "INSERT INTO event(owner,shop,kind,body) VALUES(%s,%s,'service_update',%s)",
            (
                row["owner"],
                row["shop"],
                Jsonb(
                    {
                        "ticket_ref": str(ref),
                        "operator": operator,
                        "status": status,
                        "review_decision": review_decision,
                    }
                ),
            ),
        )
        return public(c, detail(c, ref), True)
