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


def order_status(s, order_ref=None, order_item_ref=None):
    if bool(order_ref) == bool(order_item_ref):
        raise BusinessError("INVALID_ARGUMENT", "请选择一个订单或一条订单商品")
    if order_item_ref:
        order_ref = Shop(s).quote(order_item_ref).order_ref
    order = Shop(s).order(order_ref)
    pickup = s.shop == "mall" and order["order_sn"].startswith("SW")
    status = order["status"]
    if pickup and order["raw_status"] == 2:
        try:
            prep = pickup_summary(s.member, [order["order_ref"]]).get(order["order_ref"], {})
        except HTTPException as exc:
            raise BusinessError("ORDER_STATUS_UNAVAILABLE", "暂时无法核对店铺备货进度") from exc
        status = "待自提" if prep.get("pickup_ready", True) else "备货中"
    return {
        "order_ref": order["order_ref"],
        "order_sn": order["order_sn"],
        "status": status,
        "created": order.get("create_time"),
        "items": order["items"],
        "fulfillment": "到店自提" if pickup else "以商家实际履约为准",
        "tracking_available": False,
        "tracking_note": "这是本机模拟下单的自提订单，无快递轨迹。"
        if pickup
        else "当前连接器未接入快递轨迹，无法确认包裹位置或预计送达时间。",
        "next_step": {
            "待自提": "可在订单详情确认提货。",
            "备货中": "等各店备货完成后，可在订单详情确认提货。",
        }.get(status, "有异常可以联系人工核对。"),
        "url": "/orders?" + urlencode(
            {"detail": order["order_ref"]} if pickup else {"number": order["order_sn"]}
        ),
    }
