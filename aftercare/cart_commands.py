"""Immutable cart intents and merchant transaction receipts. No inferred success."""

from fastapi import HTTPException
from psycopg.types.json import Jsonb
from .db import db
from .shopping import merchant
from .contracts import BusinessError


def own(s, operation):
    with db() as c:
        row = c.execute(
            "SELECT * FROM cart_command WHERE id=%s AND owner=%s AND shop=%s",
            (operation, s.owner, s.shop),
        ).fetchone()
    if not row:
        raise BusinessError("NOT_FOUND", "没有找到本人的购物车操作")
    return row


def prepare(s, operation, payload, *, source_event=None, chat=None):
    if s.shop != "mall":
        raise BusinessError("CAPABILITY_UNAVAILABLE", "当前商店未提供购物车服务")
    with db() as c:
        if source_event is not None:
            event = c.execute(
                "SELECT * FROM event WHERE id=%s AND owner=%s AND shop=%s AND kind='tool'",
                (source_event, s.owner, s.shop),
            ).fetchone()
            if (
                not event
                or event["body"].get("name") != "prepare_cart_addition"
                or not event["body"].get("result", {}).get("ok")
            ):
                raise BusinessError("NOT_FOUND", "这张商品卡不属于当前账号")
            product = event["body"]["result"]["data"]["product"]
            if (
                payload["mode"] != "set"
                or payload["quantity"] <= payload["previous"]
                or payload["sku"] not in {v["sku"] for v in product["variants"]}
            ):
                raise BusinessError(
                    "INVALID_ARGUMENT", "请在原商品卡上核对规格及加入数量"
                )
            chat = event["chat"]
        c.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
            (f"cart/{s.owner}/{s.shop}",),
        )
        old = c.execute(
            "SELECT * FROM cart_command WHERE id=%s OR (source_event IS NOT NULL AND source_event=%s)",
            (operation, source_event),
        ).fetchone()
        if old:
            if (
                old["owner"] != s.owner
                or old["shop"] != s.shop
                or old["payload"] != payload
                or old["source_event"] != source_event
            ):
                raise BusinessError("CART_CONFLICT", "原购物车请求已固定，请重新核对")
            return old["id"]
        c.execute(
            "INSERT INTO cart_command(id,owner,shop,source_event,chat,payload) VALUES(%s,%s,%s,%s,%s,%s)",
            (operation, s.owner, s.shop, source_event, chat, Jsonb(payload)),
        )
    return operation


def remember(s, operation, outcome):
    with db() as c:
        c.execute(
            "UPDATE cart_command SET receipt=%s,applied=now() WHERE id=%s AND owner=%s AND shop=%s AND receipt IS NULL",
            (Jsonb(outcome["receipt"]), operation, s.owner, s.shop),
        )
    return {"state": "APPLIED", **outcome}


def result(s, operation):
    row = own(s, operation)
    if row.get("rejection"):
        return {
            "state": "CONFLICT",
            "operation": str(operation),
            "message": row["rejection"],
        }
    try:
        outcome = merchant("cart-commands/" + str(operation), member=s.member)
    except HTTPException as exc:
        if exc.status_code == 404 and row["receipt"] is None:
            return {"state": "PENDING", "operation": str(operation)}
        raise BusinessError(
            "CART_RESULT_UNKNOWN",
            "暂时无法核对原操作结果，请稍后查询；不会重新创建操作",
        ) from exc
    return remember(s, operation, outcome)


def execute(s, operation):
    row = own(s, operation)
    if row.get("rejection"):
        raise BusinessError("CART_CONFLICT", row["rejection"])
    try:
        outcome = merchant(
            "cart-commands",
            member=s.member,
            body={"operation": str(operation), **row["payload"]},
        )
    except HTTPException as exc:
        if exc.status_code == 409:
            with db() as c:
                c.execute(
                    "UPDATE cart_command SET rejection=%s WHERE id=%s AND owner=%s AND shop=%s AND receipt IS NULL",
                    (
                        "购物车或库存已变化，请重新打开商品卡核对。",
                        operation,
                        s.owner,
                        s.shop,
                    ),
                )
            raise BusinessError(
                "CART_CONFLICT",
                "购物车或库存已变化，这次没有按旧数量修改。请重新核对。",
            ) from exc
        # Query the SAME merchant operation after an unknown response; never infer from quantity.
        return result(s, operation)
    return remember(s, operation, outcome)


def by_event(s, event):
    with db() as c:
        row = c.execute(
            "SELECT id FROM cart_command WHERE source_event=%s AND owner=%s AND shop=%s",
            (event, s.owner, s.shop),
        ).fetchone()
    if not row:
        return {"state": "UNCONFIRMED"}
    return {"operation": str(row["id"]), **result(s, row["id"])}
