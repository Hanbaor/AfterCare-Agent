"""Read-only customer shopping/order helpers. No payment or fictional logistics."""

from urllib.parse import urlencode

from fastapi import HTTPException

from . import catalog
from .commerce import Shop
from .contracts import BusinessError
from .shopping import merchant, pickup_summary


def compare(s, product_ids):
    if not 2 <= len(product_ids) <= 3 or len(set(product_ids)) != len(product_ids):
        raise BusinessError("INVALID_ARGUMENT", "请选择 2—3 件不同商品对比")
    items = [catalog.detail(s, pid) for pid in product_ids]
    keys = sorted(
        {a["key"] for p in items for v in p["variants"] for a in v["attributes"]}
    )
    rows = [
        {
            "label": "品牌",
            "values": [p.get("brand") or "未提供" for p in items],
            "kind": "text",
        },
        {
            "label": "当前有货最低价",
            "values": [p["price_cents"] for p in items],
            "kind": "money",
        },
        {
            "label": "库存件数",
            "values": [sum(v["stock"] for v in p["variants"]) for p in items],
            "kind": "number",
        },
        {
            "label": "规格",
            "values": [
                " / ".join(v["label"] for v in p["variants"]) or "未提供" for p in items
            ],
            "kind": "text",
        },
    ]
    for spec_name in dict.fromkeys(
        v["name"] for p in items for v in p.get("specifications", [])
    ):
        rows.append(
            {
                "label": spec_name,
                "values": [
                    next(
                        (
                            v["value"]
                            for v in p.get("specifications", [])
                            if v["name"] == spec_name
                        ),
                        "未提供",
                    )
                    for p in items
                ],
                "kind": "text",
            }
        )
    for key in keys:
        rows.append(
            {
                "label": key,
                "values": [
                    " / ".join(
                        dict.fromkeys(
                            a["value"]
                            for v in p["variants"]
                            for a in v["attributes"]
                            if a["key"] == key
                        )
                    )
                    or "未提供"
                    for p in items
                ],
                "kind": "text",
            }
        )
    return {
        "items": items,
        "rows": rows,
        "note": "仅比较商城当前记录；没有维护的性能参数不能视为相同、为零或已验证。",
    }


def cart(s):
    catalog.supported(s)
    try:
        result = merchant("cart", member=s.member)
    except HTTPException as exc:
        raise BusinessError(
            "CART_UNAVAILABLE", "购物车暂时无法读取，请稍后重试"
        ) from exc
    return {
        **result,
        "quantity": sum(line["quantity"] for line in result["lines"]),
        "url": "/bag",
    }


def cart_preview(s, product_id, quantity=1, variant_hint=None):
    from .product_context import matching_variants

    product = catalog.detail(s, product_id)
    matches = (
        matching_variants(product["variants"], variant_hint) if variant_hint else []
    )
    return {
        "product": product,
        "quantity": quantity,
        "suggested_sku": matches[0]["sku"] if len(matches) == 1 else None,
        "variant_hint": variant_hint,
        "requires_customer_selection": True,
        "note": "请顾客选择具体规格并点击确认加入购物车。尚未修改购物车，也没有下单。",
    }


STAGE_LABELS = {
    "ORDER_PLACED": "已下单",
    "PACKED": "技师调校打包",
    "PICKED_UP": "快递已揽收",
    "IN_TRANSIT": "干线运输中",
    "OUT_FOR_DELIVERY": "同城派送中",
    "DELIVERED": "已签收",
}


def _shipment_events(order_ref: str) -> list[dict]:
    if not str(order_ref).isdecimal():
        return []
    try:
        from .db import db
        from .time_format import utc_text

        with db() as conn:
            rows = conn.execute(
                """SELECT carrier, tracking_no, stage, location, description, created
                   FROM shipment_event WHERE order_id=%s
                   ORDER BY created DESC, id DESC LIMIT 6""",
                (int(order_ref),),
            ).fetchall()
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        return []
    return [
        {
            "carrier": r["carrier"] or "",
            "tracking_no": r["tracking_no"] or "",
            "stage": r["stage"] or "",
            "stage_label": STAGE_LABELS.get(r["stage"] or "", r["stage"] or ""),
            "location": r["location"] or "",
            "description": r["description"] or "",
            "time": utc_text(r["created"]),
        }
        for r in rows
    ]


def order_status(s, order_ref=None, order_item_ref=None):
    if bool(order_ref) == bool(order_item_ref):
        raise BusinessError("INVALID_ARGUMENT", "请选择一个订单或一条订单商品")
    if order_item_ref:
        order_ref = Shop(s).quote(order_item_ref).order_ref
    order = Shop(s).order(order_ref)
    managed = s.shop == "mall" and order["order_sn"].startswith("SW")
    status = order["status"]
    prep = {}
    if managed and order["raw_status"] in (2, 3):
        try:
            prep = pickup_summary(s.member, [order["order_ref"]]).get(order["order_ref"], {})
        except HTTPException as exc:
            raise BusinessError("ORDER_STATUS_UNAVAILABLE", "暂时无法核对店铺履约与备货进度") from exc
    is_shipping = managed and prep.get("fulfillment_mode") == "shipping"
    is_pickup = managed and not is_shipping
    carrier = prep.get("delivery_company") or ""
    tracking_no = prep.get("delivery_sn") or ""
    tracking_events = _shipment_events(order["order_ref"]) if is_shipping else []
    if tracking_events and not carrier:
        carrier = tracking_events[0].get("carrier") or ""
    if tracking_events and not tracking_no:
        tracking_no = tracking_events[0].get("tracking_no") or ""

    if managed and order["raw_status"] == 2:
        if is_shipping:
            status = "已发货 · 待签收" if prep.get("pickup_ready", True) else "待发货"
        else:
            status = "待自提" if prep.get("pickup_ready", True) else "备货中"
    elif is_shipping and order["raw_status"] == 3:
        status = "已签收"

    if is_shipping:
        fulfillment = carrier if carrier else "防震专递"
        tracking_available = bool(tracking_events or tracking_no)
        if tracking_events:
            latest = tracking_events[0]
            loc = f"（{latest['location']}）" if latest.get("location") else ""
            sn_part = f"运单号 {tracking_no}，" if tracking_no else ""
            tracking_note = f"{sn_part}最新节点：{latest['stage_label']}{loc} — {latest['description']}"
        elif tracking_no:
            tracking_note = f"已登记运单号 {tracking_no}（{carrier or '防震专递'}），承运商正在更新中转轨迹。"
        else:
            tracking_note = "乐器行正在出货调校与防震打包，发货后将同步快递运单号与物流轨迹。"
    elif is_pickup:
        fulfillment = "到店自提"
        tracking_available = False
        tracking_note = "该订单为合作乐器行到店自提订单，无快递轨迹。"
    else:
        fulfillment = "以商家实际履约为准"
        tracking_available = False
        tracking_note = "当前连接器未接入快递轨迹，无法确认包裹位置或预计送达时间。"

    next_step = {
        "待自提": "各乐器行已备货完成，可到店试音验货并在订单详情确认提货。",
        "备货中": "等各合作乐器行调校备货完成后，可在订单详情确认提货。",
        "待发货": "乐器行正在进行出货前技师调校与防震打包，发出后可在订单详情查看完整物流轨迹。",
        "已发货 · 待签收": "收到包裹验货试音无误后，可在订单详情点击「确认收货」（开启 7 天试音售后保障）。",
        "已签收": "包裹已签收，7 天内如需退换货或评价乐器，可在订单详情办理。",
    }.get(status, "有异常可以联系人工核对。")

    return {
        "order_ref": order["order_ref"],
        "order_sn": order["order_sn"],
        "status": status,
        "created": order.get("create_time"),
        "items": order["items"],
        "fulfillment": fulfillment,
        "fulfillment_mode": "shipping" if is_shipping else ("pickup" if is_pickup else "unknown"),
        "carrier": carrier or None,
        "tracking_no": tracking_no or None,
        "tracking_available": tracking_available,
        "tracking_events": tracking_events,
        "tracking_note": tracking_note,
        "next_step": next_step,
        "url": "/orders?" + urlencode(
            {"detail": order["order_ref"]} if managed else {"number": order["order_sn"]}
        ),
    }
