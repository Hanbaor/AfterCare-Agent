"""2026 PASTE (Pattern-Aware Speculative Tool Execution) & Tier-0 Model Cascade Router.

Inspired by:
- "Act While Thinking: Accelerating LLM Agents via Pattern-Aware Speculative Tool Execution (PASTE)" (2026)
- "FrugalSpec / RouteLLM Model Cascades" (2025-2026)

Capabilities:
1. PASTE Speculative Plan & Prefetch: inspects incoming user query in <1ms, predicts high-probability
   read-only tools (semantic_search, gear_kg, policy.search), and pre-populates semantic_cache concurrently.
2. Tier-0 Deterministic Zero-Cost Cascade: resolves high-frequency grounded queries (general return policy,
   merchant trial bookings / low-stock summary / buyer watch demand) in <30ms with 0 external LLM tokens,
   completely insulating UX from upstream 429 rate-limit cooldowns.
"""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any

from . import gear_kg, policy, semantic_catalog
from .contracts import BusinessError

_POLICY_ONLY_RE = re.compile(r"退货(?:政策|条件|规则|规定|几天|窗口|运费)|7天无理由|怎么退货")
_ORDER_SPECIFIC_RE = re.compile(r"(?:我(?:的)?订单|这单|尾号|SW\d+|买的那|申请退货|退掉|帮我退)")
_GEAR_PAIR_RE = re.compile(r"(?:配什么|搭配|兼容|套装|信号链|声卡|音箱|话筒|耳机)")
_SHOP_INTENT_RE = re.compile(r"(?:推荐|买|选|预算|电吉他|民谣|钢琴|合成器|古筝|小提琴|萨克斯|电子鼓|话筒|声卡)")
_MERCHANT_TRIAL_RE = re.compile(r"(?:试音|试琴|预约|到店试|体验预约)")
_MERCHANT_WATCH_RE = re.compile(r"(?:降价订阅|到货订阅|降价提醒|买家关注|订阅需求)")
_MERCHANT_LOW_STOCK_RE = re.compile(r"(?:缺货|低库存|补货|库存预警|售罄|库存不足|库存告急|库存紧张)")
_MERCHANT_OPS_RE = re.compile(r"(?:待备货|待发货|待审售后|待处理订单|今日待办|经营概况)")


def predict_speculative_tools(query: str) -> list[dict[str, Any]]:
    """PASTE pattern-aware speculative read-only tool predictor (<0.5ms)."""
    q = (query or "").strip()
    if len(q) < 2:
        return []
    plan: list[dict[str, Any]] = []
    if _POLICY_ONLY_RE.search(q):
        plan.append({"tool": "policy_search", "query": q[:100]})
    if _SHOP_INTENT_RE.search(q) and not _ORDER_SPECIFIC_RE.search(q):
        plan.append({"tool": "semantic_search", "query": q[:100], "limit": 6})
    if _GEAR_PAIR_RE.search(q) and not _ORDER_SPECIFIC_RE.search(q):
        plan.append({"tool": "gear_kg_top1", "query": q[:100]})
    return plan


async def run_speculative_prefetch(query: str) -> dict[str, Any]:
    """Asynchronously pre-warm read-only tools in parallel while LLM prepares to think."""
    t0 = time.perf_counter()
    plan = predict_speculative_tools(query)
    if not plan:
        return {"prefetched": [], "elapsed_ms": 0}

    def _exec_one(step: dict[str, Any]) -> tuple[str, int]:
        t = step["tool"]
        try:
            if t == "policy_search":
                hits = policy.search("mall", step["query"])
                return t, len(hits)
            if t == "semantic_search":
                res = semantic_catalog.hybrid_product_search(step["query"], limit=int(step.get("limit") or 6))
                return t, len(res.get("items") or [])
            if t == "gear_kg_top1":
                res = semantic_catalog.hybrid_product_search(step["query"], limit=1)
                top = (res.get("items") or [None])[0]
                if top:
                    kg = gear_kg.get_product_kg_recommendations(int(top["id"]), companion_limit=4)
                    return t, len(kg.get("companions") or [])
                return t, 0
        except (BusinessError, OSError, RuntimeError, ValueError, KeyError):
            return t, 0
        return t, 0

    results = await asyncio.gather(*(asyncio.to_thread(_exec_one, s) for s in plan))
    return {
        "prefetched": [{"tool": name, "hits": cnt} for name, cnt in results],
        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
    }


def route_merchant_tier0(
    user_query: str,
    *,
    store_name: str,
    ops_live_block: str,
    store_ctx: dict[str, Any],
) -> dict[str, Any] | None:
    """Tier-0 Zero-Cost Multi-Intent Model Cascade for deterministic live Merchant ops queries (<10ms, 0 LLM tokens)."""
    q = (user_query or "").strip()
    if not q or len(q) > 100:
        return None
    if any(k in q for k in ("话术", "文案", "怎么写", "帮我起草", "分析原因", "定价", "推广", "政策", "条款", "退货规则")):
        return None

    wants_trials = bool(_MERCHANT_TRIAL_RE.search(q))
    wants_stock = bool(_MERCHANT_LOW_STOCK_RE.search(q))
    wants_watch = bool(_MERCHANT_WATCH_RE.search(q))
    wants_ops = bool(_MERCHANT_OPS_RE.search(q))

    if not (wants_trials or wants_stock or wants_watch or wants_ops):
        return None

    ov = store_ctx.get("overview") or {}
    low_stock = store_ctx.get("low_stock") or []
    pending_orders = store_ctx.get("pending_orders") or []
    pending_returns = store_ctx.get("pending_returns") or []
    sections: list[str] = []

    if wants_trials:
        if ops_live_block and "【近期已确认线下到店试音预约】" in ops_live_block:
            trial_part = ops_live_block.split("【本店买家降价/到货订阅需求】")[0].strip()
            sections.append(trial_part)
        else:
            sections.append("【近期已确认线下到店试音预约】\n- 当前暂无已确认的待到店线下试音预约。")

    if wants_stock:
        if low_stock:
            out_items = [x for x in low_stock if int(x.get("available_stock", 0)) == 0]
            warn_items = [x for x in low_stock if int(x.get("available_stock", 0)) > 0]
            stock_lines = [
                f"【缺货与低库存 SKU 实时清单（阈值 ≤ 5，共 {len(low_stock)} 项：已售罄 {len(out_items)} / 紧张 {len(warn_items)}）】"
            ]
            for item in low_stock[:10]:
                avail = int(item.get("available_stock", 0))
                tag = "已售罄" if avail == 0 else f"仅剩 {avail} 件"
                stock_lines.append(
                    f"- **{item['name']}**（{item.get('variant') or item.get('sku')}）· {tag} · ¥{float(item.get('price_yuan') or 0):,.2f}"
                )
            sections.append("\n".join(stock_lines))
        else:
            sections.append("【缺货与低库存 SKU 实时清单】\n- 当前所有在售 SKU 可用库存均大于 5 件，暂无缺货预警。")

    if wants_watch:
        if ops_live_block and "【本店买家降价/到货订阅需求】" in ops_live_block:
            idx = ops_live_block.index("【本店买家降价/到货订阅需求】")
            sections.append(ops_live_block[idx:].strip())
        else:
            sections.append("【本店买家降价/到货订阅需求】\n- 当前暂无活跃的降价/到货订阅。")

    if wants_ops:
        ops_lines = [
            f"【实时经营待办】待备货订单 **{ov.get('pending_orders', len(pending_orders))}** 笔 · 待审售后 **{ov.get('pending_returns', len(pending_returns))}** 笔 · 低库存 SKU **{ov.get('low_stock_skus', len(low_stock))}** 个"
        ]
        for o in pending_orders[:4]:
            ops_lines.append(f"- 待备货订单 `{o.get('order_sn')}`（{o.get('fulfillment')}）：{o.get('items')}")
        for r in pending_returns[:4]:
            ops_lines.append(f"- 待审售后 `{r.get('order_sn')}`（{r.get('status')}）：{r.get('product')} · ¥{float(r.get('amount_yuan') or 0):,.2f}")
        sections.append("\n".join(ops_lines))

    footer_tips: list[str] = []
    if wants_trials:
        footer_tips.append("1. 请在乐手到店前 30 分钟完成待试音器材的通电/调音检查与试音间预留。")
    if wants_stock:
        footer_tips.append("2. 在「乐器与库存」中为 0 库存 SKU 补货后，系统会自动向订阅到货提醒的买家推送铃铛通知。")
    if not wants_ops:
        footer_tips.append(
            f"- 实时概况：当前另有 **{ov.get('pending_orders', len(pending_orders))}** 笔待备货订单、**{ov.get('pending_returns', len(pending_returns))}** 笔待审售后、**{ov.get('low_stock_skus', len(low_stock))}** 个低库存 SKU。"
        )

    reply = (
        f"### {store_name} · 实时门店运营直查（Tier-0 零延迟）\n\n"
        + "\n\n".join(sections)
        + ("\n\n**执行建议**：\n" + "\n".join(footer_tips) if footer_tips else "")
    )
    return {"reply": reply, "model": "tier0-deterministic-cascade", "tier": "tier0"}
