"""Grounded Side-by-Side Instrument Comparator with CoALA Long-Term Memory Personalization."""

from __future__ import annotations

import logging
import re
from typing import Any

import psycopg
from fastapi import APIRouter, HTTPException, Query, Request

from . import auth, memory
from .db import db
from .product_images import cover_images
from .storefront import derived_specs

logger = logging.getLogger(__name__)
router = APIRouter(tags=["comparator"])


def _optional_owner(request: Request) -> str:
    try:
        user = auth.session(request)
        if user and isinstance(user, dict):
            return str(user.get("owner") or "")
    except (HTTPException, OSError, RuntimeError, ValueError, KeyError, psycopg.Error):
        pass
    return ""


def compare_products(product_ids: list[int], *, owner: str = "") -> dict[str, Any]:
    """Compare 2 to 3 live CC Shop instruments across specs, price, musician reviews & CoALA memory."""
    unique_ids: list[int] = []
    for pid in product_ids:
        if pid not in unique_ids and pid > 0:
            unique_ids.append(pid)
        if len(unique_ids) >= 3:
            break
    if len(unique_ids) < 2:
        raise HTTPException(400, "请至少选择 2 款乐器进行对比")

    with db() as c:
        emb_rows = c.execute(
            """SELECT product_id, title, brand, category, price_cents, text_doc
               FROM product_embedding
               WHERE product_id = ANY(%s)""",
            (unique_ids,),
        ).fetchall()
        rev_rows = c.execute(
            """SELECT product_id, COUNT(*) AS cnt, COALESCE(AVG(rating), 0) AS avg_rating
               FROM product_review
               WHERE product_id = ANY(%s)
               GROUP BY product_id""",
            (unique_ids,),
        ).fetchall()

    emb_map = {int(r["product_id"]): r for r in emb_rows}
    img_map = cover_images(unique_ids)
    rev_map = {
        int(r["product_id"]): {
            "count": int(r["cnt"] or 0),
            "avg": round(float(r["avg_rating"] or 0.0), 1),
        }
        for r in rev_rows
    }

    items: list[dict[str, Any]] = []
    all_spec_keys: list[str] = []
    for pid in unique_ids:
        row = emb_map.get(pid)
        if not row:
            continue
        raw_doc = str(row.get("text_doc") or "").strip()
        # Strip leading title/brand/category echo from text_doc so 核心结构与配置 shows a clean complete highlight
        clean_sub = raw_doc
        for prefix in (row["title"], row["brand"], row["category"]):
            if prefix and clean_sub.startswith(str(prefix)):
                clean_sub = clean_sub[len(str(prefix)):].lstrip(" ·-—|，,：:")
        clean_sub = re.split(r"[。\n]", clean_sub)[0].strip()
        specs = derived_specs(
            {
                "name": row["title"],
                "brand_name": row["brand"],
                "product_category_name": row["category"],
                "sub_title": clean_sub[:96],
            },
            [],
        )
        # Exclude 品牌 & 乐器品类 because the Compare table already displays a dedicated 品牌 / 类目 row
        filtered_specs = [s for s in specs if s["name"] not in ("品牌", "乐器品类")]
        spec_dict = {s["name"]: s["value"] for s in filtered_specs}
        for s in filtered_specs:
            if s["name"] not in all_spec_keys:
                all_spec_keys.append(s["name"])
        rev = rev_map.get(pid, {"count": 0, "avg": 0.0})
        items.append(
            {
                "id": pid,
                "name": row["title"],
                "brand": row["brand"] or "CC Shop",
                "category": row["category"] or "",
                "price_cents": int(row["price_cents"] or 0),
                "image_url": img_map.get(pid, ""),
                "product_url": f"/products/{pid}",
                "review_count": rev["count"],
                "review_avg": rev["avg"],
                "specs": spec_dict,
            }
        )

    if len(items) < 2:
        raise HTTPException(404, "未找到足够的可对比在售商品")

    # Personalized CoALA memory check
    memory_notes: list[str] = []
    preferred_brands: list[str] = []
    if owner:
        try:
            mems = memory.recall_memories(owner, " ".join(i["name"] for i in items), limit=4)
            for m in mems:
                txt = str(m.get("content") or "")
                if txt:
                    memory_notes.append(txt)
                if m.get("slot_key") == "brand_affinity":
                    preferred_brands.append(txt.lower())
        except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error):
            pass

    cheapest = min(items, key=lambda x: x["price_cents"])
    flagship = max(items, key=lambda x: x["price_cents"])
    best_rated = max(items, key=lambda x: (x["review_avg"], x["review_count"]))

    is_audio_gear = any(
        k in f"{flagship['name']} {flagship['category']}"
        for k in ("话筒", "麦克风", "声卡", "音频接口", "耳机", "监听", "音箱", "话放", "压缩", "调音台", "效果器", "合成器", "音频")
    )
    flagship_use = "适合进阶录音棚与专业制作长期服役" if is_audio_gear else "适合进阶演奏与舞台录音长期服役"
    verdict_clauses = [
        f"性价比优选：**{cheapest['name']}**（¥{cheapest['price_cents'] // 100:,}，差价最高节省 ¥{(flagship['price_cents'] - cheapest['price_cents']) // 100:,}）",
        f"旗舰配置：**{flagship['name']}**（¥{flagship['price_cents'] // 100:,}，{flagship_use}）",
    ]
    if best_rated["review_count"] > 0:
        verdict_clauses.append(
            f"口碑领先：**{best_rated['name']}**（{best_rated['review_avg']}★ / {best_rated['review_count']} 条已购实评）"
        )
    verdict_text = "；".join(verdict_clauses) + "。"
    if preferred_brands:
        matched = [i for i in items if any(i["brand"].lower() in pb for pb in preferred_brands)]
        if matched:
            verdict_text += f"结合你的历史品牌偏好，更贴合你的选择是 **{matched[0]['name']}**。"

    return {
        "items": items,
        "spec_keys": all_spec_keys[:8],
        "memory_applied": memory_notes,
        "verdict": verdict_text,
        "highlights": {
            "best_value_id": cheapest["id"],
            "flagship_id": flagship["id"],
            "top_rated_id": best_rated["id"],
        },
    }


@router.get("/api/agent/compare")
def compare_endpoint(
    request: Request,
    ids: str = Query(..., description="Comma-separated 2-3 product IDs"),
):
    parsed: list[int] = []
    for tok in ids.split(","):
        tok = tok.strip()
        if tok.isdigit():
            parsed.append(int(tok))
    owner = _optional_owner(request)
    return compare_products(parsed, owner=owner)
