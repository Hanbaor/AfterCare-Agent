"""2026 ARAG (Agentic Retrieval-Augmented Generation) Personalized Storefront Feed.

3-stage multi-agent pipeline (arXiv 2025/2026 ARAG):
  1. User Understanding: fuses CoALA 3-tier memory + favorites + price watches + trial bookings.
  2. Dual-Path Retrieval: hybrid pgvector semantic search + HippoRAG 2 multi-hop companion expansion.
  3. NLI Constraint & Rationale Ranker: scores hard constraints (budget, brand, scene) and attaches grounded 1-line reasons.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, HTTPException, Query, Request

from . import auth, critic, gear_kg, memory, semantic_catalog
from .contracts import BusinessError
from .db import db
from .product_images import cover_images

logger = logging.getLogger(__name__)
router = APIRouter(tags=["arag-feed"])


def _optional_buyer(request: Request) -> str:
    try:
        user = auth.session(request)
        if user and isinstance(user, dict) and user.get("role") == "customer":
            return str(user.get("owner") or "")
    except (HTTPException, OSError, RuntimeError, ValueError, KeyError, psycopg.Error):
        pass
    return ""


def _parse_user_profile(owner: str) -> dict[str, Any]:
    """Stage 1: User Understanding from CoALA bi-temporal memory + behavioral anchors."""
    with db() as c:
        mem_rows = c.execute(
            """SELECT tier, slot_key, content, confidence
               FROM agent_memory
               WHERE owner=%s AND scope='buyer' AND valid_to IS NULL
               ORDER BY (tier='procedural') DESC, last_accessed DESC
               LIMIT 16""",
            (owner,),
        ).fetchall()
        fav_rows = c.execute(
            """SELECT target_id FROM user_favorite
               WHERE owner=%s AND target_type='product'
               ORDER BY created DESC LIMIT 12""",
            (owner,),
        ).fetchall()
        watch_rows = c.execute(
            """SELECT product_id, product_name FROM price_stock_watch
               WHERE owner=%s AND active=TRUE
               ORDER BY created_at DESC LIMIT 8""",
            (owner,),
        ).fetchall()
        trial_rows = c.execute(
            """SELECT product_id, product_name FROM store_trial_booking
               WHERE buyer_owner=%s
               ORDER BY created_at DESC LIMIT 5""",
            (owner,),
        ).fetchall()

    mem_texts = [str(r["content"] or "") for r in mem_rows]
    joined = " ".join(mem_texts)
    budget_yuan = critic.extract_budget_ceiling_yuan(joined)
    brands = [b for b in memory.KNOWN_BRANDS if b.lower() in joined.lower()]
    quiet_pref = bool(re.search(r"静音|深夜|宿舍|扰民|耳机", joined))
    stage_pref = bool(re.search(r"舞台|演出|巡演|Livehouse|乐队", joined, re.IGNORECASE))

    anchor_ids: list[int] = []
    anchor_names: dict[int, str] = {}
    for w in watch_rows:
        pid = int(w["product_id"])
        if pid not in anchor_ids:
            anchor_ids.append(pid)
            anchor_names[pid] = str(w["product_name"] or "")
    for t in trial_rows:
        pid = int(t["product_id"])
        if pid not in anchor_ids:
            anchor_ids.append(pid)
            anchor_names[pid] = str(t["product_name"] or "")
    for f in fav_rows:
        if str(f["target_id"]).isdecimal():
            pid = int(f["target_id"])
            if pid not in anchor_ids:
                anchor_ids.append(pid)

    # Synthesize semantic profile query from active semantic memories
    sem_parts = [
        str(r["content"])
        for r in mem_rows
        if r["tier"] == "semantic" and r["slot_key"] in ("primary_instrument", "music_style", "brand_affinity", "usage_context")
    ]
    profile_query = " ".join(sem_parts)[:160].strip()
    if not profile_query and anchor_names:
        profile_query = " ".join(list(anchor_names.values())[:2])[:120]

    chips: list[str] = []
    if budget_yuan:
        chips.append(f"预算 ≤ ¥{budget_yuan:,}")
    if brands:
        chips.append(f"偏好 {'/'.join(brands[:2])}")
    if quiet_pref:
        chips.append("深夜静音防扰民")
    elif stage_pref:
        chips.append("现场舞台演出")
    if anchor_ids:
        chips.append(f"关联 {len(anchor_ids)} 件关注/试音乐器")

    return {
        "owner": owner,
        "memory_count": len(mem_rows),
        "anchor_ids": anchor_ids,
        "anchor_names": anchor_names,
        "budget_yuan": budget_yuan,
        "brands": brands,
        "quiet_pref": quiet_pref,
        "stage_pref": stage_pref,
        "profile_query": profile_query,
        "chips": chips[:4],
    }


def score_and_rank_arag_candidates(
    candidates: list[dict[str, Any]],
    profile: dict[str, Any],
    *,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Stage 3: NLI Constraint & Rationale Ranker (pure offline-testable scoring kernel)."""
    budget_cents = int(profile["budget_yuan"]) * 100 if profile.get("budget_yuan") else None
    pref_brands = {b.lower() for b in (profile.get("brands") or [])}
    quiet_pref = bool(profile.get("quiet_pref"))
    stage_pref = bool(profile.get("stage_pref"))
    anchor_set = set(profile.get("anchor_ids") or [])

    by_id: dict[int, dict[str, Any]] = {}
    for c in candidates:
        pid = int(c["id"])
        price = int(c.get("price_cents") or 0)
        name = str(c.get("name") or "")
        brand = str(c.get("brand") or "")
        base = float(c.get("base_score") or 0.5)
        reason = str(c.get("reason") or "契合你的乐手偏好")

        score = base
        if c.get("source") == "hipporag2_kg":
            score += 0.22
        if brand.lower() in pref_brands or any(b in name.lower() for b in pref_brands):
            score += 0.20
            reason = f"命中偏好品牌 · {brand or name.split()[0]}"
        if budget_cents is not None and price > 0:
            if price <= budget_cents:
                score += 0.16
                if c.get("source") != "hipporag2_kg" and "偏好品牌" not in reason:
                    reason = f"符合预算上限 · ¥{profile['budget_yuan']:,} 内"
            elif price > int(budget_cents * 1.25):
                score -= 0.35
        if quiet_pref and re.search(r"静音|耳机|耳返|电鼓|监听|声卡|MIDI", name, re.IGNORECASE):
            score += 0.14
            if c.get("source") != "hipporag2_kg":
                reason = "契合静音练琴场景"
        if stage_pref and re.search(r"舞台|无线|音箱|PA|效果器|合成器|电吉他", name, re.IGNORECASE):
            score += 0.12
        if pid in anchor_set:
            # Slight demotion so fresh discoveries lead while keeping anchors if catalog narrow
            score -= 0.18

        item = {
            "id": pid,
            "name": name,
            "brand": brand or "CC Shop",
            "category": str(c.get("category") or ""),
            "price_cents": price,
            "image_url": str(c.get("image_url") or ""),
            "product_url": f"/products/{pid}",
            "source": str(c.get("source") or "coala_semantic"),
            "reason": reason,
            "arag_score": round(score, 4),
        }
        prev = by_id.get(pid)
        if prev is None or item["arag_score"] > prev["arag_score"]:
            by_id[pid] = item

    ranked = sorted(by_id.values(), key=lambda x: x["arag_score"], reverse=True)
    return ranked[:limit]


def build_arag_feed(owner: str, *, limit: int = 8) -> dict[str, Any]:
    """Execute full 3-stage ARAG personalized storefront feed for a signed-in buyer."""
    t0 = time.perf_counter()
    if not owner:
        return {"personalized": False, "items": [], "chips": [], "stages": {}}

    profile = _parse_user_profile(owner)
    if profile["memory_count"] == 0 and not profile["anchor_ids"]:
        return {"personalized": False, "items": [], "chips": [], "stages": {"user_signals": 0}}

    candidates: list[dict[str, Any]] = []
    sem_count = 0
    kg_count = 0

    # Stage 2A: Hybrid pgvector semantic retrieval guided by CoALA profile
    if profile["profile_query"]:
        max_cents = int(profile["budget_yuan"]) * 120 if profile.get("budget_yuan") else None
        try:
            sem = semantic_catalog.hybrid_product_search(
                profile["profile_query"],
                limit=12,
                max_price_cents=max_cents,
            )
            for it in sem.get("items") or []:
                candidates.append(
                    {
                        "id": int(it["id"]),
                        "name": it["name"],
                        "brand": it.get("brand") or "",
                        "category": it.get("category") or "",
                        "price_cents": int(it.get("price_cents") or 0),
                        "image_url": it.get("image_url") or "",
                        "source": "coala_semantic",
                        "base_score": float(it.get("semantic_score") or 0.55),
                        "reason": "为你精选",
                    }
                )
                sem_count += 1
        except (BusinessError, OSError, RuntimeError, ValueError, KeyError, psycopg.Error) as exc:
            logger.debug("arag semantic path skipped: %s", exc)

    # Stage 2B: HippoRAG 2 multi-hop companion expansion from user's watched/favorited/trial anchors
    for anchor_pid in profile["anchor_ids"][:2]:
        try:
            kg = gear_kg.get_product_kg_recommendations(anchor_pid, companion_limit=3)
            raw_anchor = str(profile["anchor_names"].get(anchor_pid) or kg.get("role_label") or "已关注乐器").strip()
            anchor_tokens = raw_anchor.split()
            anchor_label = " ".join(anchor_tokens[:2]) if len(anchor_tokens) >= 2 and len(" ".join(anchor_tokens[:2])) <= 14 else raw_anchor[:10].rstrip()
            for comp in kg.get("companions") or []:
                candidates.append(
                    {
                        "id": int(comp["id"]),
                        "name": comp["name"],
                        "brand": comp.get("brand") or "",
                        "category": comp.get("category") or "",
                        "price_cents": int(comp.get("price_cents") or 0),
                        "image_url": comp.get("image_url") or "",
                        "source": "hipporag2_kg",
                        "base_score": 0.68,
                        "reason": f"黄金搭档 · 适配 {anchor_label}",
                    }
                )
                kg_count += 1
        except (BusinessError, OSError, RuntimeError, ValueError, KeyError, psycopg.Error) as exc:
            logger.debug("arag kg expansion skipped for %s: %s", anchor_pid, exc)

    ranked = score_and_rank_arag_candidates(candidates, profile, limit=limit)
    missing_img_ids = [it["id"] for it in ranked if not it["image_url"]]
    if missing_img_ids:
        covers = cover_images(missing_img_ids)
        for it in ranked:
            if not it["image_url"] and it["id"] in covers:
                it["image_url"] = covers[it["id"]]

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "personalized": len(ranked) >= 2,
        "chips": profile["chips"],
        "elapsed_ms": elapsed_ms,
        "stages": {
            "user_signals": profile["memory_count"] + len(profile["anchor_ids"]),
            "semantic_candidates": sem_count,
            "kg_candidates": kg_count,
            "ranked_count": len(ranked),
        },
        "items": ranked,
    }


@router.get("/api/agent/arag-feed")
def arag_feed_endpoint(
    request: Request,
    limit: Annotated[int, Query(ge=2, le=12)] = 8,
) -> dict[str, Any]:
    owner = _optional_buyer(request)
    if not owner:
        return {"personalized": False, "items": [], "chips": [], "stages": {}}
    return build_arag_feed(owner, limit=limit)
