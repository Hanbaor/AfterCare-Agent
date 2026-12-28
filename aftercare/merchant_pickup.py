"""Owner-scoped order details, dual fulfillment (shipping & pickup), and merchant preparation."""

import logging

from pymysql.cursors import DictCursor

from .dataset import connect
from .time_format import utc_text

logger = logging.getLogger(__name__)

ORDER_LINES = """
    FROM oms_order_item i
    LEFT JOIN pms_product p ON p.id=i.product_id
    LEFT JOIN ai_merchant_product mp ON mp.product_id=i.product_id
    LEFT JOIN ai_merchant_pickup ready ON ready.order_id=i.order_id AND ready.store_id=mp.store_id
"""
LINE_FIELDS = """
    CAST(i.id AS CHAR) AS order_item_ref, i.product_id, i.product_name AS title,
    i.product_sku_code AS sku, i.product_attr AS attributes, i.product_quantity AS quantity,
    CAST(ROUND(i.real_amount*i.product_quantity*100) AS SIGNED) AS amount_cents,
    mp.store_id, ready.buyer_note, ready.ready_at
"""
SELLER_LINES = "p.brand_id=%s AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))"


def order_summary(member, orders):
    if not orders:
        return {}
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT CAST(o.id AS CHAR) AS order_ref,
                      COALESCE(o.delivery_company, '') AS delivery_company,
                      COALESCE(o.delivery_sn, '') AS delivery_sn,
                      COUNT(DISTINCT mp.store_id) AS store_count,
                      COUNT(DISTINCT CASE WHEN ready.order_id IS NOT NULL THEN mp.store_id END) AS ready_count
               FROM oms_order o JOIN oms_order_item i ON i.order_id=o.id
               LEFT JOIN ai_merchant_product mp ON mp.product_id=i.product_id
               LEFT JOIN ai_merchant_pickup ready ON ready.order_id=o.id AND ready.store_id=mp.store_id
               WHERE o.member_id=%s AND o.delete_status=0 AND o.id IN %s
                 AND o.status IN (2, 3) AND o.order_sn LIKE 'SW%%'
               GROUP BY o.id, o.delivery_company, o.delivery_sn""",
            (member, tuple(orders)),
        )
        return {
            row["order_ref"]: {
                "store_count": row["store_count"],
                "ready_count": row["ready_count"],
                "pickup_ready": row["store_count"] == row["ready_count"],
                "fulfillment_mode": "pickup" if row["delivery_company"] == "到店自提" else "shipping",
                "delivery_company": row["delivery_company"] or "",
                "delivery_sn": row["delivery_sn"] or "",
            }
            for row in cursor.fetchall()
        }


def order_detail(ref, *, member=None, seller=None):
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        args = [ref]
        member_clause = ""
        if member is not None:
            member_clause = " AND member_id=%s"
            args.append(member)
        cursor.execute(
            """SELECT CAST(id AS CHAR) AS order_ref, order_sn, status AS raw_status, create_time,
                      receive_time, delivery_company, delivery_sn,
                      receiver_name, receiver_phone, receiver_detail_address, receiver_province AS buyer_order_note,
                      CAST(ROUND(COALESCE(freight_amount,0)*100) AS SIGNED) AS freight_cents, CAST(ROUND(pay_amount*100) AS SIGNED) AS paid_cents
               FROM oms_order WHERE id=%s AND delete_status=0""" + member_clause,
            args,
        )
        order = cursor.fetchone()
        if not order:
            return {
                "status": 404,
                "detail": "没有找到本店的订单明细" if seller is not None else "没有找到这笔订单",
            }
        return read_lines(cursor, order, seller)


def read_lines(cursor, order, seller):
    args = [order["order_ref"]]
    seller_clause = ""
    if seller is not None:
        seller_clause = " AND " + SELLER_LINES
        args.extend(seller)
    cursor.execute(
        "SELECT " + LINE_FIELDS + ORDER_LINES +
        " WHERE i.order_id=%s" + seller_clause + " ORDER BY i.id",
        args,
    )
    lines = cursor.fetchall()
    if seller is not None and not lines:
        return {"status": 404, "detail": "没有找到本店的订单明细"}

    managed = order["order_sn"].startswith("SW")
    pickup = managed and order["delivery_company"] == "到店自提"
    shipping = managed and order["delivery_company"] != "到店自提"
    sections = {}
    for line in lines:
        store = line.pop("store_id")
        note, ready = line.pop("buyer_note"), line.pop("ready_at")
        section = sections.setdefault(store, {
            "store_id": store,
            "ready": managed and (store is None or ready is not None or order["raw_status"] == 3),
            "ready_at": utc_text(ready),
            "buyer_note": note,
            "items": [],
        })
        section["items"].append(line)
    result = {
        **order,
        "create_time": utc_text(order["create_time"]),
        "receive_time": utc_text(order["receive_time"]),
        "pickup": pickup,
        "shipping": shipping,
        "fulfillment_mode": "shipping" if shipping else "pickup",
        "pickup_ready": managed and all(item["ready"] for item in sections.values()),
        "sections": list(sections.values()),
    }
    if seller is not None:
        result.pop("paid_cents", None)
        result["can_prepare"] = (
            managed
            and order["raw_status"] == 2
            and any(section["store_id"] == seller[1] and not section["ready"] for section in sections.values())
        )
    return result


def set_order_fulfillment(member, ref, payload):
    mode = payload["mode"]
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT id, status, order_sn FROM oms_order
               WHERE id=%s AND member_id=%s AND delete_status=0 FOR UPDATE""",
            (ref, member),
        )
        order = cursor.fetchone()
        if not order:
            return {"status": 404, "detail": "没有找到本人的订单"}
        if order["status"] != 2 or not order["order_sn"].startswith("SW"):
            return {"status": 409, "detail": "当前订单状态不可修改交付方式"}
        cursor.execute("SELECT 1 FROM ai_merchant_pickup WHERE order_id=%s LIMIT 1", (ref,))
        if cursor.fetchone():
            return {"status": 409, "detail": "已有乐器行登记备货或发货，无法再修改交付方式"}
        if mode == "shipping":
            from decimal import Decimal
            from .shipping import calculate_freight_cents, record_shipment_event

            cursor.execute("SELECT CAST(ROUND(total_amount*100) AS SIGNED) AS sub FROM oms_order WHERE id=%s", (ref,))
            sub_row = cursor.fetchone()
            sub_cents = int((sub_row or {}).get("sub") or 0)
            method = payload.get("shipping_method") or "standard_express"
            freight_cents = calculate_freight_cents(method, sub_cents)
            carrier_pending = "大件木架专运（待发货）" if method == "pro_wooden_crate" else "顺丰防震专递（待发货）"
            cursor.execute(
                """UPDATE oms_order
                   SET delivery_company=%s,
                       freight_amount=%s,
                       pay_amount=total_amount+%s,
                       receiver_name=%s,
                       receiver_phone=%s,
                       receiver_detail_address=%s,
                       receiver_province=%s
                   WHERE id=%s""",
                (
                    carrier_pending,
                    Decimal(freight_cents) / 100,
                    Decimal(freight_cents) / 100,
                    payload["receiver_name"].strip(),
                    payload["receiver_phone"].strip(),
                    payload["receiver_address"].strip(),
                    (payload.get("note") or "").strip()[:32],
                    ref,
                ),
            )
            mall.commit()
            try:
                record_shipment_event(
                    int(ref),
                    "ORDER_PLACED",
                    f"订单已确认，配送方式：{carrier_pending.replace('（待发货）', '')}",
                    carrier=carrier_pending,
                    location="CC Shop",
                )
            except Exception:
                logger.warning("failed to record ORDER_PLACED shipment event for order %s", ref, exc_info=True)
            return {"ok": True, "order_ref": str(ref), "fulfillment_mode": mode, "freight_cents": freight_cents}
        else:
            cursor.execute(
                """UPDATE oms_order
                   SET delivery_company='到店自提',
                       freight_amount=0,
                       pay_amount=total_amount,
                       receiver_province=%s
                   WHERE id=%s""",
                ((payload.get("note") or "").strip()[:32], ref),
            )
        mall.commit()
        return {"ok": True, "order_ref": str(ref), "fulfillment_mode": mode, "freight_cents": 0}


def prepare_order(seller, ref, actor, payload):
    brand, store, _ = seller
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT o.status, o.order_sn, o.delivery_company, o.delivery_sn FROM oms_order o
               WHERE o.id=%s AND o.delete_status=0 AND EXISTS (
                   SELECT 1 FROM oms_order_item i
                   JOIN ai_merchant_product mp ON mp.product_id=i.product_id
                   JOIN pms_product p ON p.id=i.product_id
                   WHERE i.order_id=o.id AND p.brand_id=%s AND mp.store_id=%s
               ) FOR UPDATE""",
            (ref, brand, store),
        )
        order = cursor.fetchone()
        if not order:
            return {"status": 404, "detail": "没有找到本店可备货或发货的订单"}
        cursor.execute(
            "SELECT operation_id,buyer_note,ready_at FROM ai_merchant_pickup WHERE order_id=%s AND store_id=%s",
            (ref, store),
        )
        previous = cursor.fetchone()
        carrier = (payload.get("carrier") or "").strip()[:64]
        tracking_no = (payload.get("tracking_no") or "").strip()[:64]
        note_text = (payload.get("buyer_note") or "").strip()
        if carrier and tracking_no and tracking_no not in note_text:
            note_text = f"【{carrier} · 单号 {tracking_no}】" + (f" {note_text}" if note_text else "")
        note_text = note_text[:300]

        if previous:
            if (previous["operation_id"], previous["buyer_note"]) != (payload["operation_id"], note_text):
                return {"status": 409, "detail": "这笔订单已有备货或发货记录，请刷新核对"}
            return {"order_ref": str(ref), "ready_at": utc_text(previous["ready_at"])}

        if order["status"] != 2 or not order["order_sn"].startswith("SW"):
            return {"status": 409, "detail": "当前订单无法标记备货或发货"}

        is_shipping = order["delivery_company"] != "到店自提"
        if is_shipping and carrier and tracking_no:
            cursor.execute(
                "UPDATE oms_order SET delivery_company=%s, delivery_sn=%s WHERE id=%s",
                (carrier, tracking_no, ref),
            )

        cursor.execute(
            """INSERT INTO ai_merchant_pickup(order_id,store_id,operation_id,actor,buyer_note,ready_at)
               VALUES(%s,%s,%s,%s,%s,UTC_TIMESTAMP(6))""",
            (ref, store, payload["operation_id"], actor, note_text),
        )
        cursor.execute(
            "SELECT ready_at FROM ai_merchant_pickup WHERE order_id=%s AND store_id=%s",
            (ref, store),
        )
        ready_at = cursor.fetchone()["ready_at"]
        mall.commit()
        if is_shipping:
            try:
                from .shipping import record_shipment_event
                desc = note_text or f"合作乐器行已完成质检打包并交寄 {carrier or '防震专递'}"
                record_shipment_event(
                    int(ref),
                    "PICKED_UP" if tracking_no else "PACKED",
                    desc,
                    store_id=store,
                    carrier=carrier or (order["delivery_company"] or ""),
                    tracking_no=tracking_no or (order["delivery_sn"] or ""),
                    location="合作乐器行发货仓",
                )
            except Exception:
                logger.warning("failed to record prepare shipment event for order %s", ref, exc_info=True)
        return {"order_ref": str(ref), "ready_at": utc_text(ready_at)}


def confirm_receipt(member, ref):
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT status, delivery_company FROM oms_order
               WHERE id=%s AND member_id=%s AND order_sn LIKE 'SW%%' AND delete_status=0 FOR UPDATE""",
            (ref, member),
        )
        row = cursor.fetchone()
        if not row:
            return {"status": 404, "detail": "没有找到本人的订单"}
        if row["status"] == 2:
            cursor.execute(
                "UPDATE oms_order SET status=3, confirm_status=1, receive_time=UTC_TIMESTAMP() WHERE id=%s",
                (ref,),
            )
            mall.commit()
            if row["delivery_company"] != "到店自提":
                try:
                    from .shipping import record_shipment_event
                    record_shipment_event(
                        int(ref),
                        "DELIVERED",
                        "买家已确认收货，开启 7 天试音售后保障",
                        carrier=row["delivery_company"] or "",
                        location="收货地址",
                    )
                except Exception:
                    logger.warning("failed to record DELIVERED shipment event for order %s", ref, exc_info=True)
        elif row["status"] != 3:
            return {"status": 409, "detail": "当前订单状态不可确认收货"}
        return {"receipt_status": "已签收" if row["delivery_company"] != "到店自提" else "已提货"}
