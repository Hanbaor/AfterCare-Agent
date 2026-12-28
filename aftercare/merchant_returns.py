"""Seller decisions over the mall's existing return lifecycle."""

from pymysql.cursors import DictCursor

from .dataset import connect
from .time_format import utc_text

TRANSITIONS = {"approve": (0, 1), "reject": (0, 3), "receive": (1, 2)}

SELLER_SCOPE = """
    FROM oms_order_return_apply a
    JOIN ai_return_item_link link ON link.application_id=a.id
    JOIN oms_order_item i ON i.id=link.order_item_id AND i.order_id=a.order_id
        AND i.product_id=a.product_id
    JOIN oms_order o ON o.id=i.order_id
    JOIN pms_product p ON p.id=i.product_id
    LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
    WHERE o.delete_status=0 AND p.brand_id=%s
      AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))
"""


def review_queue(ownership, payload):
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        filters = []
        args = list(ownership)
        if payload["status"] is not None:
            filters.append("a.status=%s")
            args.append(payload["status"])
        if keyword := payload["keyword"]:
            filters.append("(LOCATE(%s, o.order_sn)>0 OR LOCATE(%s, a.product_name)>0)")
            args.extend((keyword, keyword))
        clause = SELLER_SCOPE + "".join(" AND " + f for f in filters)
        cursor.execute(
            """SELECT a.id, o.order_sn, a.product_name AS title, i.product_sku_code AS sku,
                      link.quantity, CAST(ROUND(a.return_amount*100) AS SIGNED) AS amount_cents,
                      a.reason, a.description, a.status, a.create_time AS created_at,
                      (
                        SELECT e.buyer_note FROM ai_merchant_return_event e
                        WHERE e.application_id=a.id ORDER BY e.recorded_at DESC,e.operation_id DESC LIMIT 1
                      ) AS buyer_note"""
            + clause
            + " ORDER BY a.create_time DESC,a.id DESC LIMIT 51 OFFSET %s",
            (*args, 50 * (payload["page"] - 1)),
        )
        rows = cursor.fetchall()
        return {
            "items": [{**row, "id": str(row["id"]), "created_at": utc_text(row["created_at"])}
                      for row in rows[:50]],
            "has_more": len(rows) > 50,
        }


def review_return(ownership, actor, payload):
    ref, decision, operation = (payload[k] for k in ("id", "decision", "operation_id"))
    previous, next_status = TRANSITIONS[decision]
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT a.status, a.return_amount, link.quantity, i.product_quantity,
                      i.real_amount*i.product_quantity AS sale_amount """
            + SELLER_SCOPE + " AND a.id=%s FOR UPDATE",
            (*ownership, ref),
        )
        claim = cursor.fetchone()
        if not claim:
            return {"status": 404, "detail": "本店没有这笔可处理的售后申请"}
        cursor.execute(
            """SELECT store_id,actor,decision,buyer_note,after_status FROM ai_merchant_return_event
               WHERE application_id=%s AND operation_id=%s""",
            (ref, operation),
        )
        already = cursor.fetchone()
        if already:
            if (already["store_id"], already["actor"], already["decision"], already["buyer_note"]) != (
                ownership[1], actor, decision, payload["buyer_note"]
            ):
                return {"status": 409, "detail": "这次操作编号已用于其他审核内容"}
            return {"application_ref": str(ref), "raw_status": already["after_status"]}
        if claim["status"] != previous:
            return {"status": 409, "detail": "申请状态已变化，请刷新进度后再处理"}
        if decision != "reject" and (
            claim["return_amount"] is None
            or claim["return_amount"] < 0
            or claim["sale_amount"] is None
            or claim["return_amount"] > claim["sale_amount"]
            or claim["quantity"] <= 0
            or claim["quantity"] != claim["product_quantity"]
        ):
            return {"status": 409, "detail": "申请金额或数量需要平台人工核对"}
        if decision == "receive":
            cursor.execute(
                """UPDATE oms_order_return_apply SET status=%s,receive_time=UTC_TIMESTAMP(),
                   receive_man=%s,receive_note=%s WHERE id=%s""",
                (next_status, actor, payload["buyer_note"], ref),
            )
        else:
            cursor.execute(
                """UPDATE oms_order_return_apply SET status=%s,handle_time=UTC_TIMESTAMP(),
                   handle_man=%s,handle_note=%s WHERE id=%s""",
                (next_status, actor, payload["buyer_note"], ref),
            )
        cursor.execute(
            """INSERT INTO ai_merchant_return_event(application_id,operation_id,store_id,actor,
                                        decision,before_status,after_status,buyer_note,recorded_at)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,UTC_TIMESTAMP(6))""",
            (ref, operation, ownership[1], actor, decision, previous, next_status, payload["buyer_note"]),
        )
        mall.commit()
        return {"application_ref": str(ref), "raw_status": next_status}


def buyer_return_history(member, ref):
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT a.status,e.decision,e.buyer_note,e.recorded_at FROM oms_order_return_apply a
               JOIN oms_order o ON o.id=a.order_id
               LEFT JOIN ai_merchant_return_event e ON e.application_id=a.id
               WHERE o.member_id=%s AND o.delete_status=0 AND a.id=%s
               ORDER BY e.recorded_at,e.operation_id""",
            (member, ref),
        )
        rows = cursor.fetchall()
        if not rows:
            return {"status": 404, "detail": "没有找到本人的售后申请"}
        return {
            "raw_status": rows[0]["status"],
            "items": [
                {"decision": row["decision"], "buyer_note": row["buyer_note"],
                 "recorded_at": utc_text(row["recorded_at"])}
                for row in rows if row["decision"]
            ],
        }
