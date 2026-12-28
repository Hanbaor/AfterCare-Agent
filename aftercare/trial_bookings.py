"""O2O In-Store Musical Instrument Trial Booking API (Buyer + Tenant-Isolated Merchant)."""

from __future__ import annotations

import logging
import re
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import amap, auth, notifications
from .db import db
from .time_format import utc_text

logger = logging.getLogger(__name__)
router = APIRouter(tags=["trial-bookings"])
SessionUser = Annotated[dict, Depends(auth.session)]

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VALID_SLOTS = ("10:30–12:00", "14:00–16:00", "16:30–18:30", "19:00–20:30")


class TrialCreate(BaseModel):
    product_id: int = Field(ge=1)
    product_name: str = Field(default="", max_length=200)
    store_id: str = Field(default="", max_length=80)
    preferred_date: str = Field(min_length=10, max_length=10)
    time_slot: Literal["10:30–12:00", "14:00–16:00", "16:30–18:30", "19:00–20:30"] = "14:00–16:00"
    buyer_phone: str = Field(min_length=6, max_length=32)
    note: str = Field(default="", max_length=200)


def _format_booking(r: dict) -> dict:
    loc = amap.store_location_info(owner=r["merchant_owner"], name=r["store_name"])
    return {
        "id": str(r["id"]),
        "buyer_owner": r["buyer_owner"],
        "merchant_owner": r["merchant_owner"],
        "store_id": r["store_id"],
        "store_name": r["store_name"],
        "store_address": r["store_address"] or loc.get("address", ""),
        "amap_nav_url": loc.get("amap_nav_url", ""),
        "product_id": int(r["product_id"]),
        "product_name": r["product_name"],
        "preferred_date": r["preferred_date"],
        "time_slot": r["time_slot"],
        "buyer_phone": r["buyer_phone"],
        "note": r["note"],
        "status": r["status"],
        "created_at": utc_text(r["created_at"]),
    }


@router.post("/api/trials")
def create_trial_booking(body: TrialCreate, user: SessionUser):
    if not _DATE_RE.match(body.preferred_date):
        raise HTTPException(400, "预约日期格式需为 YYYY-MM-DD")

    with db() as c:
        store_row = None
        if body.store_id:
            store_row = c.execute(
                """SELECT id, owner, name, COALESCE(pickup_address, '') AS pickup_address
                   FROM merchant_store WHERE id::text = %s AND shop='mall'""",
                (body.store_id,),
            ).fetchone()
        if not store_row:
            # Look up store from product_image ownership
            store_row = c.execute(
                """SELECT ms.id, ms.owner, ms.name, COALESCE(ms.pickup_address, '') AS pickup_address
                   FROM product_image pi
                   JOIN merchant_store ms ON ms.id = pi.store_id
                   WHERE pi.product_id = %s
                   LIMIT 1""",
                (body.product_id,),
            ).fetchone()
        if not store_row:
            store_row = c.execute(
                """SELECT id, owner, name, COALESCE(pickup_address, '') AS pickup_address
                   FROM merchant_store WHERE shop='mall' AND status='APPROVED'
                   ORDER BY created ASC LIMIT 1"""
            ).fetchone()

        merchant_owner = str(store_row["owner"]) if store_row else "cc_guitar_atelier"
        store_id = str(store_row["id"]) if store_row else ""
        store_name = str(store_row["name"]) if store_row else "木鸣吉他与贝斯工坊"
        loc = amap.store_location_info(owner=merchant_owner, name=store_name, db_row=store_row)
        store_addr = loc.get("address") or str((store_row or {}).get("pickup_address") or "")

        row = c.execute(
            """INSERT INTO store_trial_booking
               (buyer_owner, merchant_owner, store_id, store_name, store_address,
                product_id, product_name, preferred_date, time_slot, buyer_phone, note, status)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'CONFIRMED')
               RETURNING *""",
            (
                user["owner"],
                merchant_owner,
                store_id,
                store_name,
                store_addr,
                body.product_id,
                body.product_name.strip() or f"乐器 #{body.product_id}",
                body.preferred_date,
                body.time_slot,
                body.buyer_phone.strip(),
                body.note.strip(),
            ),
        ).fetchone()

    notifications.push_notification(
        user["owner"],
        category="order_care",
        title=f"线下试音已确认 · {store_name[:18]}",
        body=f"{body.preferred_date} {body.time_slot} 试音《{(body.product_name or f'商品 #{body.product_id}')[:22]}》，地址：{store_addr}",
        link_url="/account",
        dedupe_key=f"trial:{row['id']}",
    )
    return {"ok": True, "booking": _format_booking(row)}


@router.get("/api/trials/mine")
def list_my_trials(user: SessionUser):
    with db() as c:
        rows = c.execute(
            """SELECT * FROM store_trial_booking
               WHERE buyer_owner = %s
               ORDER BY created_at DESC LIMIT 20""",
            (user["owner"],),
        ).fetchall()
    return {"items": [_format_booking(r) for r in rows]}


@router.post("/api/trials/{booking_id}/cancel")
def cancel_my_trial(booking_id: UUID, user: SessionUser):
    with db() as c:
        row = c.execute(
            """UPDATE store_trial_booking
               SET status = 'CANCELLED'
               WHERE id = %s AND buyer_owner = %s AND status = 'CONFIRMED'
               RETURNING *""",
            (booking_id, user["owner"]),
        ).fetchone()
    if not row:
        raise HTTPException(404, "未找到可取消的试音预约")
    return {"ok": True, "booking": _format_booking(row)}


@router.get("/api/merchant/trials")
def list_merchant_trials(user: SessionUser):
    if user.get("role") != "merchant":
        raise HTTPException(403, "仅商家可查看本店试音预约")
    with db() as c:
        rows = c.execute(
            """SELECT * FROM store_trial_booking
               WHERE merchant_owner = %s
               ORDER BY created_at DESC LIMIT 25""",
            (user["owner"],),
        ).fetchall()
    return {"items": [_format_booking(r) for r in rows]}


@router.post("/api/merchant/trials/{booking_id}/complete")
def complete_merchant_trial(booking_id: UUID, user: SessionUser):
    if user.get("role") != "merchant":
        raise HTTPException(403, "仅商家可核销本店试音预约")
    with db() as c:
        row = c.execute(
            """UPDATE store_trial_booking
               SET status = 'COMPLETED'
               WHERE id = %s AND merchant_owner = %s AND status = 'CONFIRMED'
               RETURNING *""",
            (booking_id, user["owner"]),
        ).fetchone()
    if not row:
        raise HTTPException(404, "未找到待核销的试音预约")
    return {"ok": True, "booking": _format_booking(row)}
