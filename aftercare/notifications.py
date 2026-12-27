"""Proactive Agent Notifications & Price/Restock Watchlist API for CC Shop."""

from __future__ import annotations

import logging
from typing import Annotated, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import auth
from .db import db
from .time_format import utc_text

logger = logging.getLogger(__name__)
router = APIRouter(tags=["notifications"])
SessionUser = Annotated[dict, Depends(auth.session)]


class WatchCreate(BaseModel):
    product_id: int = Field(ge=1)
    product_name: str = Field(default="", max_length=200)
    watch_type: Literal["price_drop", "restock"] = "price_drop"
    target_price_cents: int = Field(default=0, ge=0)


def push_notification(
    owner: str,
    *,
    category: str,
    title: str,
    body: str,
    link_url: str = "",
    dedupe_key: str = "",
) -> None:
    """Idempotently record a proactive Agent notification for a user."""
    if not owner or not title:
        return
    try:
        with db() as conn:
            if dedupe_key:
                conn.execute(
                    """INSERT INTO agent_notification(owner, category, title, body, link_url, dedupe_key)
                       VALUES(%s, %s, %s, %s, %s, %s)
                       ON CONFLICT (owner, dedupe_key) WHERE dedupe_key <> '' DO UPDATE SET title = EXCLUDED.title, body = EXCLUDED.body, read_at = CASE WHEN EXCLUDED.category = 'price_alert' THEN NULL ELSE agent_notification.read_at END, created_at = CASE WHEN EXCLUDED.category = 'price_alert' THEN now() ELSE agent_notification.created_at END""",
                    (owner, category, title[:160], body[:500], link_url[:240], dedupe_key[:120]),
                )
            else:
                conn.execute(
                    """INSERT INTO agent_notification(owner, category, title, body, link_url)
                       VALUES(%s, %s, %s, %s, %s)""",
                    (owner, category, title[:160], body[:500], link_url[:240]),
                )
    except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error) as exc:
        logger.debug("push_notification skipped: %s", exc)


def _sync_live_proactive_alerts(owner: str) -> None:
    """Generate real grounded proactive notifications from live A2A / memory / watch state."""
    try:
        with db() as conn:
            # 1. Surface latest A2A merchant proposal ready for buyer review
            a2a_rows = conn.execute(
                """SELECT id, state AS status, product_name AS product_title
                   FROM a2a_negotiation
                   WHERE owner = %s AND state IN ('PROPOSED', 'COUNTERED', 'ACCEPTED')
                   ORDER BY updated DESC LIMIT 2""",
                (owner,),
            ).fetchall()
            for row in a2a_rows:
                title_txt = row.get("product_title") or "协商订单"
                push_notification(
                    owner,
                    category="a2a_update",
                    title=f"A2A 售后协商有新进展 · {title_txt[:24]}",
                    body="商家侧 Agent 已给出可执行方案，可在售后协商面板核验 AP2 凭证并确认。",
                    link_url="/returns",
                    dedupe_key=f"a2a:{row['id']}:{row['status']}",
                )
            # 2. Surface CoALA memory milestone when buyer has active preferences
            mem_cnt = int(
                conn.execute(
                    "SELECT COUNT(*) AS n FROM agent_memory WHERE owner=%s AND valid_to IS NULL",
                    (owner,),
                ).fetchone()["n"]
                or 0
            )
            if mem_cnt > 0:
                push_notification(
                    owner,
                    category="memory_insight",
                    title=f"CoALA 长期记忆已记住你的 {mem_cnt} 项乐手偏好",
                    body="选琴与配单时 AI 导购将自动匹配你的预算、风格与履约偏好，随时可在个人中心查看或遗忘。",
                    link_url="/account",
                    dedupe_key=f"mem_welcome:{owner}",
                )
    except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error) as exc:
        logger.debug("sync proactive alerts skipped: %s", exc)


@router.get("/api/notifications")
def list_notifications(user: SessionUser):
    _sync_live_proactive_alerts(user["owner"])
    with db() as conn:
        rows = conn.execute(
            """SELECT id, category, title, body, link_url, read_at, created_at
               FROM agent_notification
               WHERE owner = %s
               ORDER BY created_at DESC
               LIMIT 25""",
            (user["owner"],),
        ).fetchall()
        unread = sum(1 for r in rows if r["read_at"] is None)
    return {
        "unread_count": unread,
        "items": [
            {
                "id": str(r["id"]),
                "category": r["category"],
                "title": r["title"],
                "body": r["body"],
                "link_url": r["link_url"],
                "read": r["read_at"] is not None,
                "created_at": utc_text(r["created_at"]),
            }
            for r in rows
        ],
    }


@router.post("/api/notifications/{notif_id}/read")
def mark_notification_read(notif_id: UUID, user: SessionUser):
    with db() as conn:
        res = conn.execute(
            """UPDATE agent_notification
               SET read_at = COALESCE(read_at, now())
               WHERE id = %s AND owner = %s
               RETURNING id""",
            (notif_id, user["owner"]),
        ).fetchone()
    if not res:
        raise HTTPException(404, "通知不存在")
    return {"ok": True, "id": str(notif_id)}


@router.post("/api/notifications/read-all")
def mark_all_notifications_read(user: SessionUser):
    with db() as conn:
        conn.execute(
            "UPDATE agent_notification SET read_at = now() WHERE owner = %s AND read_at IS NULL",
            (user["owner"],),
        )
    return {"ok": True}


@router.get("/api/watches")
def list_watches(user: SessionUser):
    with db() as conn:
        rows = conn.execute(
            """SELECT id, product_id, product_name, watch_type, target_price_cents, created_at
               FROM price_stock_watch
               WHERE owner = %s AND active = TRUE
               ORDER BY created_at DESC
               LIMIT 50""",
            (user["owner"],),
        ).fetchall()
    return {
        "items": [
            {
                "id": str(r["id"]),
                "product_id": int(r["product_id"]),
                "product_name": r["product_name"],
                "watch_type": r["watch_type"],
                "target_price_cents": int(r["target_price_cents"] or 0),
                "created_at": utc_text(r["created_at"]),
            }
            for r in rows
        ]
    }


@router.post("/api/watches")
def upsert_watch(body: WatchCreate, user: SessionUser):
    with db() as conn:
        row = conn.execute(
            """INSERT INTO price_stock_watch(owner, product_id, product_name, watch_type, target_price_cents, active)
               VALUES(%s, %s, %s, %s, %s, TRUE)
               ON CONFLICT (owner, product_id)
               DO UPDATE SET
                 product_name = EXCLUDED.product_name,
                 watch_type = EXCLUDED.watch_type,
                 target_price_cents = EXCLUDED.target_price_cents,
                 active = TRUE
               RETURNING id, product_id, product_name, watch_type, target_price_cents""",
            (
                user["owner"],
                body.product_id,
                body.product_name.strip() or f"商品 #{body.product_id}",
                body.watch_type,
                body.target_price_cents,
            ),
        ).fetchone()
    label = "降价提醒" if body.watch_type == "price_drop" else "到货提醒"
    push_notification(
        user["owner"],
        category="price_alert",
        title=f"已开启{label} · {(body.product_name or f'商品 #{body.product_id}')[:26]}",
        body="CC Shop 智能监测将实时跟踪该乐器价格与现货库存变化，有变动第一时间提醒你。",
        link_url=f"/products/{body.product_id}",
        dedupe_key=f"watch:{body.product_id}:{body.watch_type}",
    )
    return {
        "ok": True,
        "id": str(row["id"]),
        "product_id": int(row["product_id"]),
        "watch_type": row["watch_type"],
    }


@router.delete("/api/watches/{product_id}")
def delete_watch(product_id: int, user: SessionUser):
    with db() as conn:
        conn.execute(
            "DELETE FROM price_stock_watch WHERE owner = %s AND product_id = %s",
            (user["owner"], product_id),
        )
    return {"ok": True, "product_id": product_id}


def notify_watchers_on_inventory_change(
    *,
    product_id: int,
    stock: int,
    expected_stock: int,
    price_cents: int | None = None,
    expected_price_cents: int | None = None,
    product_name: str = "",
) -> int:
    """Event-driven proactive agent hook: notify subscribed buyers immediately on restock or price drop."""
    is_restock = stock > 0 and expected_stock == 0
    is_price_drop = (
        price_cents is not None
        and expected_price_cents is not None
        and expected_price_cents > 0
        and price_cents < expected_price_cents
    )
    if not is_restock and not is_price_drop:
        return 0

    sent = 0
    with db() as conn:
        rows = conn.execute(
            """SELECT owner, product_name, watch_type, target_price_cents
               FROM price_stock_watch
               WHERE product_id = %s AND active = TRUE""",
            (product_id,),
        ).fetchall()
        for r in rows:
            buyer = str(r["owner"])
            pname = product_name or str(r["product_name"] or f"乐器 #{product_id}")
            wtype = str(r["watch_type"] or "both")
            target = r["target_price_cents"]
            if is_restock and wtype in ("restock", "both"):
                push_notification(
                    conn,
                    owner=buyer,
                    kind="restock",
                    title=f"到货提醒 · 《{pname[:22]}》已补货",
                    body=f"你关注的乐器已补货至 {stock} 件，可随时前往商品页下单或预约到店试音。",
                    link=f"/products/{product_id}",
                    dedupe_key=f"restock:{buyer}:{product_id}:{stock}",
                )
                sent += 1
            if (
                is_price_drop
                and wtype in ("price_drop", "both")
                and price_cents is not None
                and expected_price_cents
                and (target is None or price_cents <= int(target))
            ):
                drop_yuan = (expected_price_cents - price_cents) / 100.0
                now_yuan = price_cents / 100.0
                push_notification(
                    conn,
                    owner=buyer,
                    kind="price_drop",
                    title=f"降价提醒 · 《{pname[:22]}》直降 ¥{drop_yuan:,.0f}",
                    body=f"现价 ¥{now_yuan:,.2f}（原价 ¥{expected_price_cents / 100:,.2f}），已触发你的心愿降价订阅。",
                    link=f"/products/{product_id}",
                    dedupe_key=f"price_drop:{buyer}:{product_id}:{price_cents}",
                )
                sent += 1
    return sent
