"""Buyer account dashboard summary, favorites (wishlist & followed shops), and own reviews."""

import asyncio
import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from . import auth
from .db import db
from .merchants import merchant_backend
from .product_images import cover_images
from .shopping import merchant as mall_merchant
from .shopping import pickup_summary
from .storefront import card, list_shops, rating_summaries
from .time_format import utc_text

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/account")
SessionUser = Annotated[dict, Depends(auth.session)]


class FavoriteToggle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_type: Literal["product", "shop"]
    target_id: str = Field(min_length=1, max_length=64)


def _optional_user(request: Request):
    try:
        return auth.session(request)
    except HTTPException:
        return None


@router.get("/favorites")
def get_favorites(request: Request):
    user = _optional_user(request)
    if not user or user["role"] != "customer":
        return {"product_ids": [], "shop_ids": []}
    with db() as conn:
        rows = conn.execute(
            "SELECT target_type, target_id FROM user_favorite WHERE owner=%s ORDER BY created DESC LIMIT 200",
            (user["owner"],),
        ).fetchall()
    return {
        "product_ids": [int(r["target_id"]) for r in rows if r["target_type"] == "product" and str(r["target_id"]).isdecimal()],
        "shop_ids": [str(r["target_id"]) for r in rows if r["target_type"] == "shop"],
    }


@router.post("/favorites")
def toggle_favorite(body: FavoriteToggle, user: SessionUser):
    if user["role"] != "customer":
        raise HTTPException(403, "仅限买家账号收藏或关注")
    tid = body.target_id.strip()
    if body.target_type == "product" and not tid.isdecimal():
        raise HTTPException(400, "无效的商品编号")
    with db() as conn:
        existing = conn.execute(
            "SELECT 1 FROM user_favorite WHERE owner=%s AND target_type=%s AND target_id=%s",
            (user["owner"], body.target_type, tid),
        ).fetchone()
        if existing:
            conn.execute(
                "DELETE FROM user_favorite WHERE owner=%s AND target_type=%s AND target_id=%s",
                (user["owner"], body.target_type, tid),
            )
            saved = False
        else:
            conn.execute(
                "INSERT INTO user_favorite(owner, target_type, target_id) VALUES(%s, %s, %s) ON CONFLICT DO NOTHING",
                (user["owner"], body.target_type, tid),
            )
            saved = True
        follower_count = None
        if body.target_type == "shop":
            follower_count = int(
                conn.execute(
                    "SELECT COUNT(*) AS cnt FROM user_favorite WHERE target_type='shop' AND target_id=%s",
                    (tid,),
                ).fetchone()["cnt"]
            )
    return {"saved": saved, "target_type": body.target_type, "target_id": tid, "follower_count": follower_count}


def _build_summary(owner: str):
    with db() as conn:
        bind = conn.execute(
            "SELECT member FROM binding WHERE owner=%s AND shop='mall'", (owner,)
        ).fetchone()
        fav_rows = conn.execute(
            "SELECT target_type, target_id FROM user_favorite WHERE owner=%s ORDER BY created DESC LIMIT 100",
            (owner,),
        ).fetchall()
        rev_rows = conn.execute(
            """SELECT id, product_id, rating, variant_label, comment, verified_purchase, created
               FROM product_review WHERE owner=%s ORDER BY created DESC LIMIT 30""",
            (owner,),
        ).fetchall()
        addr_count = int(
            conn.execute(
                "SELECT COUNT(*) AS cnt FROM shipping_address WHERE owner=%s", (owner,)
            ).fetchone()["cnt"]
        )
        ticket_open = int(
            conn.execute(
                "SELECT COUNT(*) AS cnt FROM ticket WHERE owner=%s AND shop='mall' AND status IN ('OPEN','IN_PROGRESS')",
                (owner,),
            ).fetchone()["cnt"]
        )
        returns_pending = int(
            conn.execute(
                "SELECT COUNT(*) AS cnt FROM action WHERE owner=%s AND shop='mall' AND state IN ('WAITING_APPROVAL','APPROVED','SUBMITTING','UNCERTAIN')",
                (owner,),
            ).fetchone()["cnt"]
        )
    if bind:
        try:
            from .dataset import connect as mall_connect

            with mall_connect() as mall, mall.cursor() as cur:
                cur.execute(
                    """SELECT COUNT(*) FROM oms_order_return_apply a
                       JOIN oms_order o ON o.id=a.order_id
                       WHERE o.member_id=%s AND o.delete_status=0 AND a.status IN (0, 1)""",
                    (int(bind["member"]),),
                )
                returns_pending = max(returns_pending, int(cur.fetchone()[0] or 0))
        except (OSError, ValueError, TypeError) as exc:
            logger.warning("account summary returns count failed: %s", exc)

    fav_pids = [int(r["target_id"]) for r in fav_rows if r["target_type"] == "product" and str(r["target_id"]).isdecimal()]
    fav_sids = [str(r["target_id"]) for r in fav_rows if r["target_type"] == "shop"]
    rev_pids = [int(r["product_id"]) for r in rev_rows]
    need_pids = list(dict.fromkeys(fav_pids + rev_pids))

    # Fetch product cards for favorites + reviews
    products_map = {}
    if need_pids:
        raw = merchant_backend("public", "products_by_ids", {"ids": need_pids}).get("items", [])
        imgs = cover_images([int(p["id"]) for p in raw])
        rats = rating_summaries([int(p["id"]) for p in raw])
        for p in raw:
            pid = int(p["id"])
            products_map[pid] = card(p, imgs.get(pid), rats.get(pid))

    favorite_products = [products_map[pid] for pid in fav_pids if pid in products_map]

    all_shops = list_shops() if fav_sids else []
    shops_by_id = {s["id"]: s for s in all_shops}
    followed_shops = [shops_by_id[sid] for sid in fav_sids if sid in shops_by_id]

    my_reviews = []
    for r in rev_rows:
        pid = int(r["product_id"])
        prod = products_map.get(pid)
        my_reviews.append(
            {
                "id": str(r["id"]),
                "product_id": pid,
                "product_name": prod["name"] if prod else f"商品 #{pid}",
                "product_image": prod["image_url"] if prod else None,
                "rating": int(r["rating"]),
                "variant_label": r["variant_label"],
                "comment": r["comment"],
                "verified_purchase": bool(r["verified_purchase"]),
                "created_at": utc_text(r["created"]),
            }
        )

    # Order counts & recent 3 orders from mall
    orders_summary = {"total": 0, "in_progress": 0, "completed": 0, "recent": []}
    if bind:
        member = str(bind["member"])
        try:
            all_res = mall_merchant("orders", member=member, params={"keyword": "", "page": 1, "state": "all"})
            prog_res = mall_merchant("orders", member=member, params={"keyword": "", "page": 1, "state": "pickup"})
            comp_res = mall_merchant("orders", member=member, params={"keyword": "", "page": 1, "state": "completed"})
            items = (all_res.get("items") or [])[:4]
            sw_refs = [row["order_ref"] for row in items if row.get("raw_status") == 2 and str(row.get("order_sn", "")).startswith("SW")]
            prep_map = pickup_summary(member, sw_refs) if sw_refs else {}
            states = ["待付款", "待发货", "已发货", "已完成", "已关闭", "无效"]
            recent = []
            for row in items:
                st = row.get("raw_status")
                prep = prep_map.get(row["order_ref"], {})
                is_ship = prep.get("fulfillment_mode") == "shipping"
                label = (
                    (("已发货 · 待签收" if prep.get("pickup_ready", True) else "待发货") if is_ship else ("待自提" if prep.get("pickup_ready", True) else "备货中"))
                    if st == 2 and str(row.get("order_sn", "")).startswith("SW")
                    else (states[st] if isinstance(st, int) and 0 <= st < len(states) else "待核实")
                )
                recent.append(
                    {
                        "order_ref": row["order_ref"],
                        "order_sn": row["order_sn"],
                        "status": label,
                        "raw_status": st,
                        "fulfillment_mode": "shipping" if is_ship else "pickup",
                        "create_time": utc_text(row.get("create_time")),
                        "amount_cents": row.get("amount_cents"),
                        "items": row.get("items") or [],
                    }
                )
            orders_summary = {
                "total": int(all_res.get("total") or 0),
                "in_progress": int(prog_res.get("total") or 0),
                "completed": int(comp_res.get("total") or 0),
                "recent": recent,
            }
        except (HTTPException, OSError, ValueError, KeyError, TypeError) as exc:
            logger.warning("account summary orders fetch failed: %s", exc)

    return {
        "owner": owner,
        "orders": orders_summary,
        "returns_pending": returns_pending,
        "tickets_open": ticket_open,
        "addresses_count": addr_count,
        "reviews_count": len(my_reviews),
        "reviews": my_reviews,
        "favorites_count": len(favorite_products),
        "favorite_products": favorite_products,
        "followed_shops_count": len(followed_shops),
        "followed_shops": followed_shops,
    }


@router.get("/summary")
async def account_summary(user: SessionUser):
    if user["role"] != "customer":
        raise HTTPException(403, "仅限买家账号查看个人中心")
    return await asyncio.to_thread(_build_summary, user["owner"])
