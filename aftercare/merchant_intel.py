"""Merchant AI Ops Intelligence & Demand Radar (strictly tenant-isolated per store)."""

from __future__ import annotations

import logging
from typing import Any

import psycopg

from . import semantic_catalog
from .contracts import BusinessError
from .db import db

logger = logging.getLogger(__name__)



ASOS_BUYER_INTENTS = [
    ("深夜静音练琴", "深夜宿舍静音练琴不扰民"),
    ("卧室人声录音", "卧室翻唱人声电容话筒录音声卡"),
    ("舞台电吉他音箱", "现场演出电吉他电子管音箱效果器"),
    ("国风民乐独奏", "古典音乐会古筝琵琶二胡民乐"),
    ("节奏与打击乐", "爵士鼓电子鼓手碟打击乐"),
    ("钢琴与合成器", "88键重锤舞台电钢琴模拟合成器"),
]


def compute_agentic_share_of_search(store_product_ids: set[int]) -> dict[str, Any]:
    """2026 Agentic Share-of-Search (ASoS): measure store Top-5 AI visibility across core buyer intents."""
    total_slots = len(ASOS_BUYER_INTENTS) * 5
    total_hits = 0
    won_intents: list[dict[str, Any]] = []
    opportunity_intents: list[str] = []

    if not store_product_ids:
        return {
            "share_pct": 0.0,
            "total_hits": 0,
            "total_slots": total_slots,
            "intents_won": 0,
            "intents_total": len(ASOS_BUYER_INTENTS),
            "won_intents": [],
            "opportunity_intents": [label for label, _ in ASOS_BUYER_INTENTS[:3]],
        }

    for label, query in ASOS_BUYER_INTENTS:
        try:
            res = semantic_catalog.hybrid_product_search(query, limit=5)
            items = res.get("items") or []
        except (BusinessError, OSError, RuntimeError, ValueError, KeyError, psycopg.Error):
            items = []
        hits = []
        for idx, it in enumerate(items, start=1):
            if int(it.get("id") or 0) in store_product_ids:
                hits.append((idx, str(it.get("name") or "")))
        if hits:
            total_hits += len(hits)
            won_intents.append(
                {
                    "intent": label,
                    "best_rank": hits[0][0],
                    "hits_in_top5": len(hits),
                    "top_product": hits[0][1][:24],
                }
            )
        else:
            opportunity_intents.append(label)

    return {
        "share_pct": round(100.0 * total_hits / max(1, total_slots), 1),
        "total_hits": total_hits,
        "total_slots": total_slots,
        "intents_won": len(won_intents),
        "intents_total": len(ASOS_BUYER_INTENTS),
        "won_intents": won_intents[:4],
        "opportunity_intents": opportunity_intents[:3],
    }


def build_merchant_intelligence(
    *,
    owner: str,
    store_id: str,
    store_name: str,
    catalog_items: list[dict[str, Any]],
    sku_low_stock: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Synthesize live low-stock alerts, buyer price-watch demand signals, review health & AI readiness."""
    # 1. Analyze tenant's own live catalog SKUs for low-stock & zero-stock risks
    low_stock: list[dict[str, Any]] = []
    out_of_stock = 0
    total_stock = 0
    product_ids: list[int] = []
    pid_to_name: dict[int, str] = {}

    for item in catalog_items:
        pid = int(item.get("id") or 0)
        if pid > 0 and pid not in pid_to_name:
            product_ids.append(pid)
            pid_to_name[pid] = str(item.get("name") or f"商品 #{pid}")
        stk = int(item.get("stock") or 0)
        total_stock += max(0, stk)
        if stk <= 0:
            out_of_stock += 1
        if stk <= 5:
            low_stock.append(
                {
                    "product_id": pid,
                    "name": str(item.get("name") or ""),
                    "sku_code": str(item.get("sku_code") or ""),
                    "variant": str(item.get("variant") or "标准规格"),
                    "stock": stk,
                    "price_cents": int(item.get("price_cents") or 0),
                }
            )
    if sku_low_stock is not None:
        low_stock = [
            {
                "product_id": int(s.get("product_id") or 0),
                "name": str(s.get("name") or ""),
                "sku_code": str(s.get("sku_code") or s.get("sku") or ""),
                "variant": str(s.get("variant") or "标准规格"),
                "stock": int(s.get("available_stock", s.get("stock", 0)) or 0),
                "price_cents": int(s.get("price_cents") or round(float(s.get("price_yuan") or 0) * 100)),
            }
            for s in sku_low_stock
        ]
        out_of_stock = sum(1 for x in low_stock if x["stock"] <= 0)
    low_stock.sort(key=lambda x: (x["stock"], -x["price_cents"]))

    # 2. Query Postgres for tenant-isolated buyer demand signals, reviews, A2A & CoALA SOPs
    watch_signals: list[dict[str, Any]] = []
    review_count = 0
    review_avg = 0.0
    low_rating_reviews: list[dict[str, Any]] = []
    active_a2a = 0
    sop_count = 0
    upcoming_trials: list[dict[str, Any]] = []

    try:
        with db() as c:
            if store_id:
                pg_pids = c.execute(
                    "SELECT DISTINCT product_id FROM product_image WHERE store_id = %s",
                    (store_id,),
                ).fetchall()
                for pr in pg_pids:
                    ppid = int(pr["product_id"])
                    if ppid not in pid_to_name:
                        product_ids.append(ppid)
                        pid_to_name[ppid] = ""
            if product_ids:
                w_rows = c.execute(
                    """SELECT product_id, MAX(product_name) AS pname,
                              COUNT(*) AS watchers,
                              COUNT(*) FILTER (WHERE watch_type = 'restock') AS restock_watchers
                       FROM price_stock_watch
                       WHERE active = TRUE AND product_id = ANY(%s)
                       GROUP BY product_id
                       ORDER BY watchers DESC, product_id DESC
                       LIMIT 6""",
                    (product_ids,),
                ).fetchall()
                for r in w_rows:
                    pid = int(r["product_id"])
                    watch_signals.append(
                        {
                            "product_id": pid,
                            "name": pid_to_name.get(pid) or r["pname"] or f"商品 #{pid}",
                            "watchers": int(r["watchers"] or 0),
                            "restock_watchers": int(r["restock_watchers"] or 0),
                        }
                    )

                r_agg = c.execute(
                    """SELECT COUNT(*) AS cnt, COALESCE(AVG(rating), 0) AS avg_r
                       FROM product_review
                       WHERE product_id = ANY(%s)""",
                    (product_ids,),
                ).fetchone()
                review_count = int(r_agg["cnt"] or 0)
                review_avg = round(float(r_agg["avg_r"] or 0.0), 2)

                r_low = c.execute(
                    """SELECT product_id, rating, comment
                       FROM product_review
                       WHERE product_id = ANY(%s) AND rating <= 4
                       ORDER BY created DESC LIMIT 3""",
                    (product_ids,),
                ).fetchall()
                for r in r_low:
                    pid = int(r["product_id"])
                    low_rating_reviews.append(
                        {
                            "product_id": pid,
                            "name": pid_to_name.get(pid) or f"商品 #{pid}",
                            "rating": int(r["rating"]),
                            "snippet": str(r["comment"] or "")[:72],
                        }
                    )

            active_a2a = int(
                c.execute(
                    """SELECT COUNT(*) AS n FROM a2a_negotiation
                       WHERE store_id::text = %s AND state IN ('PROPOSED', 'COUNTERED', 'ACCEPTED')""",
                    (store_id,),
                ).fetchone()["n"]
                or 0
            )
            sop_count = int(
                c.execute(
                    "SELECT COUNT(*) AS n FROM agent_memory WHERE owner = %s AND valid_to IS NULL",
                    (owner,),
                ).fetchone()["n"]
                or 0
            )
            t_rows = c.execute(
                """SELECT id, buyer_owner, product_id, product_name, preferred_date, time_slot, buyer_phone
                   FROM store_trial_booking
                   WHERE merchant_owner = %s AND status = 'CONFIRMED'
                   ORDER BY preferred_date ASC, created_at DESC LIMIT 5""",
                (owner,),
            ).fetchall()
            for tr in t_rows:
                upcoming_trials.append(
                    {
                        "id": str(tr["id"]),
                        "buyer_owner": tr["buyer_owner"],
                        "product_id": int(tr["product_id"]),
                        "product_name": tr["product_name"],
                        "preferred_date": tr["preferred_date"],
                        "time_slot": tr["time_slot"],
                    }
                )
    except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error) as exc:
        logger.debug("merchant intelligence postgres query partial fallback: %s", exc)

    # 2b. Compute 2026 Agentic Share-of-Search (ASoS) AI visibility
    asos = compute_agentic_share_of_search(set(product_ids))

    # 3. Synthesize actionable operational insights
    recommendations: list[str] = []
    if out_of_stock > 0:
        recommendations.append(f"有 {out_of_stock} 个规格已断货，建议优先补货并触发到货提醒转化。")
    if low_stock:
        top_ls = low_stock[0]
        recommendations.append(
            f"低库存预警：{(top_ls['name'] if len(top_ls['name']) <= 24 else top_ls['name'][:22].rstrip() + '…')}（{(top_ls['variant'] if len(top_ls['variant']) <= 16 else top_ls['variant'][:14].rstrip() + '…')}）仅余 {top_ls['stock']} 件，建议及时补库。"
        )
    if watch_signals:
        top_w = watch_signals[0]
        recommendations.append(
            f"买家需求雷达：《{(top_w['name'] if len(top_w['name']) <= 24 else top_w['name'][:22].rstrip() + '…')}》已有 {top_w['watchers']} 位买家开启降价/到货订阅，可考虑小幅促销或现货推广。"
        )
    if upcoming_trials:
        t0 = upcoming_trials[0]
        p_name = str(t0["product_name"] or "").strip()
        short_p = p_name if len(p_name) <= 28 else p_name[:26].rstrip() + "…"
        is_string_or_key = any(k in p_name for k in ("吉他", "贝斯", "提琴", "古筝", "琵琶", "二胡", "古琴", "钢琴", "尤克里里"))
        prep_action = "请提前调音备琴" if is_string_or_key else "请提前完成通电检测与试音间备货"
        recommendations.append(
            f"线下试音提醒：乐手 {t0['buyer_owner']} 已预约 {t0['preferred_date']} {t0['time_slot']} 到店试音《{short_p}》，{prep_action}。"
        )
    if active_a2a > 0:
        recommendations.append(f"当前有 {active_a2a} 笔 跨店售后协商待确认执行，及时闭环可显著提升店铺口碑。")
    if not recommendations:
        recommendations.append("当前店铺库存健康、乐手评价稳定，可通过 Copilot 规划新品组合套装。")

    return {
        "store_id": store_id,
        "store_name": store_name,
        "sku_count": len(catalog_items),
        "product_count": len(product_ids),
        "total_stock": total_stock,
        "out_of_stock_count": out_of_stock,
        "low_stock_count": len(low_stock),
        "low_stock_items": low_stock[:6],
        "watch_demand_total": sum(w["watchers"] for w in watch_signals),
        "watch_signals": watch_signals,
        "review_count": review_count,
        "review_avg": review_avg,
        "improvement_reviews": low_rating_reviews,
        "active_a2a_count": active_a2a,
        "coala_sop_count": sop_count,
        "upcoming_trials": upcoming_trials,
        "agentic_share_of_search": asos,
        "recommendations": recommendations,
    }
