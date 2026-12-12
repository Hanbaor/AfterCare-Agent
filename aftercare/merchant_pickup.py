"""Owner-scoped order details and merchant pickup readiness in the mall."""

from pymysql.cursors import DictCursor

from .dataset import connect
from .time_format import utc_text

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
                      COUNT(DISTINCT mp.store_id) AS store_count,
                      COUNT(DISTINCT CASE WHEN ready.order_id IS NOT NULL THEN mp.store_id END) AS ready_count
               FROM oms_order o JOIN oms_order_item i ON i.order_id=o.id
               LEFT JOIN ai_merchant_product mp ON mp.product_id=i.product_id
               LEFT JOIN ai_merchant_pickup ready ON ready.order_id=o.id AND ready.store_id=mp.store_id
               WHERE o.member_id=%s AND o.delete_status=0 AND o.id IN %s
                 AND o.status=2 AND o.order_sn LIKE 'SW%%' AND o.delivery_company='到店自提'
               GROUP BY o.id""",
            (member, tuple(orders)),
        )
        return {row["order_ref"]: {
            "store_count": row["store_count"], "ready_count": row["ready_count"],
            "pickup_ready": row["store_count"] == row["ready_count"],
        } for row in cursor.fetchall()}


def order_detail(ref, *, member=None, seller=None):
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        args = [ref]
        member_clause = ""
        if member is not None:
            member_clause = " AND member_id=%s"
            args.append(member)
        cursor.execute(
            """SELECT CAST(id AS CHAR) AS order_ref, order_sn, status AS raw_status, create_time,
                      receive_time, delivery_company,
                      CAST(ROUND(pay_amount*100) AS SIGNED) AS paid_cents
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

    pickup = order["order_sn"].startswith("SW") and order["delivery_company"] == "到店自提"
    sections = {}
    for line in lines:
        store = line.pop("store_id")
        note, ready = line.pop("buyer_note"), line.pop("ready_at")
        section = sections.setdefault(store, {
            "store_id": store,
            "ready": pickup and (store is None or ready is not None or order["raw_status"] == 3),
            "ready_at": utc_text(ready), "buyer_note": note,
            "items": [],
        })
        section["items"].append(line)
    result = {
        **order, "create_time": utc_text(order["create_time"]),
        "receive_time": utc_text(order["receive_time"]), "pickup": pickup,
        "pickup_ready": pickup and all(item["ready"] for item in sections.values()),
        "sections": list(sections.values()),
    }
    if seller is not None:
        # The recorded order total may include products sold by a different store.
        result.pop("paid_cents")
        result["can_prepare"] = (
            pickup and order["raw_status"] == 2
            and any(section["store_id"] == seller[1] and not section["ready"] for section in sections.values())
        )
    return result


def prepare_order(seller, ref, actor, payload):
    brand, store, _ = seller
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT o.status, o.order_sn, o.delivery_company FROM oms_order o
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
            return {"status": 404, "detail": "没有找到本店可备货的订单"}
        cursor.execute(
            "SELECT operation_id,buyer_note,ready_at FROM ai_merchant_pickup WHERE order_id=%s AND store_id=%s",
            (ref, store),
        )
        previous = cursor.fetchone()
        if previous:
            if (previous["operation_id"], previous["buyer_note"]) != (payload["operation_id"], payload["buyer_note"]):
                return {"status": 409, "detail": "这笔订单已有备货记录，请刷新核对"}
            return {"order_ref": str(ref), "ready_at": utc_text(previous["ready_at"])}
        if order["status"] != 2 or not order["order_sn"].startswith("SW") or order["delivery_company"] != "到店自提":
            return {"status": 409, "detail": "当前订单无法标记备货"}
        cursor.execute(
            """INSERT INTO ai_merchant_pickup(order_id,store_id,operation_id,actor,buyer_note,ready_at)
               VALUES(%s,%s,%s,%s,%s,UTC_TIMESTAMP(6))""",
            (ref, store, payload["operation_id"], actor, payload["buyer_note"]),
        )
        cursor.execute(
            "SELECT ready_at FROM ai_merchant_pickup WHERE order_id=%s AND store_id=%s",
            (ref, store),
        )
        ready_at = cursor.fetchone()["ready_at"]
        mall.commit()
        return {"order_ref": str(ref), "ready_at": utc_text(ready_at)}
