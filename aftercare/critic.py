"""2026 MAV (Multi-Agent Verification, arXiv:2502.20379) 4-Aspect Pre-Publication Verifier (<1ms).

Upgrades Plan-Verify-Reflect Critic into 4 independent Aspect Verifiers with consensus scoring:
  1. policy_eligibility: blocks ungrounded refund-settlement claims & policy over-promises.
  2. price_budget_grounding: audits quoted CNY prices against buyer's stated budget ceiling.
  3. acoustic_signal_chain: domain-specific musical instrument check (48V phantom power for XLR condensers, quiet-dorm caution).
  4. camel_security_isolation: strips unverified external URLs, template artifacts & leaked secret tokens.
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from .db import db

logger = logging.getLogger(__name__)

_BUDGET_RE = re.compile(
    r"(?:预算|不超过|以内|上限|最多|控制在)\s*[¥￥]?\s*(\d{3,6})(?:\s*(?:元|块|rmb|cny))?|"
    r"(\d+(?:\.\d+)?)\s*万(?:以内|左右|以下|预算)",
    re.IGNORECASE,
)
_FALSE_REFUND_SETTLED_RE = re.compile(
    r"(?:退款|款项)已(?:成功)?(?:到账|退回原支付|原路退回成功)|已为您完成退款打款"
)
_EXTERNAL_URL_RE = re.compile(r"https?://(?!aftercare\.ccatelier\.top|uri\.amap\.com)[^\s)\"'>]+", re.IGNORECASE)
_SECRET_LEAK_RE = re.compile(r"(?:pk-|sk-)[a-zA-Z0-9_-]{16,}")
_PRICE_MENTION_RE = re.compile(r"[¥￥]\s*(\d{1,3}(?:,\d{3})+|\d{3,6})(?:\.\d{1,2})?")
_XLR_CONDENSER_RE = re.compile(r"(?:U\s*87|TLM\s*10[23]|C414|NT1|AT2020|AT4040|LCT\s*440|SM7B|大振膜电容|电容录音麦|电容话筒|电容麦|电容麦克风)", re.IGNORECASE)
_POLICY_ASK_RE = re.compile(r"退货(?:政策|怎么算|规则|几天|条件|期限)|几天(?:能|可以|可)退|能退货|怎么退货|售后政策|退换政策|七天无理由")
_PHANTOM_CTX_RE = re.compile(r"(?:48V|幻象电源|声卡|音频接口|话放|调音台)", re.IGNORECASE)


@dataclass
class CriticVerdict:
    verdict: str  # PASS | REPAIRED | WARN
    final_reply: str
    issues: list[str] = field(default_factory=list)
    latency_ms: float = 0.0
    mav_aspects: dict[str, dict[str, Any]] = field(default_factory=dict)
    mav_score: float = 1.0


def extract_budget_ceiling_yuan(user_text: str) -> int | None:
    """Parse an explicit buyer budget ceiling in CNY yuan if stated."""
    m = _BUDGET_RE.search(user_text or "")
    if not m:
        return None
    if m.group(1):
        val = int(m.group(1))
        return val if 50 <= val <= 500000 else None
    if m.group(2):
        val = int(float(m.group(2)) * 10000)
        return val if 500 <= val <= 500000 else None
    return None


def verify_and_reflect(
    reply: str,
    *,
    user_query: str = "",
    evidence: dict[str, Any] | None = None,
    surface: str = "buyer_chat",
    owner: str = "",
    record: bool = False,
) -> CriticVerdict:
    """Run 4 independent MAV Aspect Verifiers before publication and repair any detected drift."""
    t0 = time.perf_counter()
    text = (reply or "").strip()
    ev = evidence or {}
    issues: list[str] = []
    repaired = False
    aspects: dict[str, dict[str, Any]] = {
        "policy_eligibility": {"passed": True, "repaired": False},
        "price_budget_grounding": {"passed": True, "repaired": False},
        "acoustic_signal_chain": {"passed": True, "repaired": False},
        "camel_security_isolation": {"passed": True, "repaired": False},
    }

    if not text:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return CriticVerdict(
            verdict="PASS",
            final_reply=text,
            issues=[],
            latency_ms=latency_ms,
            mav_aspects=aspects,
            mav_score=1.0,
        )

    # Aspect 1: Policy & Refund Settlement Honesty Verifier
    if _FALSE_REFUND_SETTLED_RE.search(text):
        issues.append("UNGROUNDED_REFUND_SETTLEMENT_CLAIM")
        text = _FALSE_REFUND_SETTLED_RE.sub(
            "退货/售后申请已按规则提交登记（实际退款到账以商家收货验收与支付通道处理为准）",
            text,
        )
        aspects["policy_eligibility"] = {"passed": False, "repaired": True}
        repaired = True
    has_confirm_draft = bool(ev.get("prepare_return_application"))
    if not has_confirm_draft and "确认页核对" in text:
        text = re.sub(r"[，,、]?\s*(?:建议|您可(?:以)?|可|请|具体退货期限和政策细节)?(?:您可(?:以)?|可|请)?在确认页核对[^。\n]*[。.]?", "", text)
        text = re.sub(r"[，,]\s*(?:建议|您可以|可)$", "。", text.rstrip())
        issues.append("PRESALE_CONFIRM_BOILERPLATE_STRIPPED")
        aspects["policy_eligibility"] = {"passed": False, "repaired": True}
        repaired = True

    if _POLICY_ASK_RE.search(user_query or "") and (
        not any(k in text for k in ("7 天", "7天", "确认收货", "退货申请", "P01-1", "试音退货"))
        or ("P01-1" not in text and "确认收货" not in text)
    ):
        has_7d = any(k in text for k in ("7 天", "7天", "试音退货"))
        issues.append("POLICY_CLAUSE_ENRICHED" if has_7d else "MISSING_RETURN_POLICY_ANSWER")
        text = (
            text
            + "\n\n**售后与退货政策参考（CC Shop 通用底线条款 P01-1 / P02-1）**："
            + "所有 6 家认证合作乐器行统一执行——顾客确认收货或到店提货后 **7 天内** 可按订单明细申请整项退货；"
            + "退回时需保持乐器/机身无明显划痕、序列号一致且原装包装与配件完整。具体订单资格需核对订单明细。"
        )
        aspects["policy_eligibility"] = {"passed": False, "repaired": True}
        repaired = True

    # Aspect 2: Price & Budget Grounding Verifier
    budget = extract_budget_ceiling_yuan(user_query)
    if budget is not None:
        mentioned_prices = [int(p.replace(",", "")) for p in _PRICE_MENTION_RE.findall(text)]
        distinct_prices = [p for p in dict.fromkeys(mentioned_prices) if p != budget and p >= 50]
        if mentioned_prices and all(p > int(budget * 1.15) for p in mentioned_prices):
            issues.append(f"BUDGET_DRIFT_ABOVE_{budget}")
            if "略高于" not in text[-100:]:
                text = (
                    text
                    + f"\n\n*注：以上部分型号略高于你提到的 ¥{budget:,} 预算，如需严格控制在 ¥{budget:,} 以内，我可以帮你筛选更贴近预算的在售规格。*"
                )
                aspects["price_budget_grounding"] = {"passed": False, "repaired": True}
                repaired = True
        elif 2 <= len(distinct_prices) <= 4 and sum(distinct_prices) > int(budget * 1.05):
            bundle_sum = sum(distinct_prices)
            issues.append(f"BUNDLE_TOTAL_{bundle_sum}_ABOVE_{budget}")
            if "整套合计" not in text and "略超" not in text[-120:]:
                text = (
                    text
                    + f"\n\n*预算核对：以上推荐组合合计约 ¥{bundle_sum:,}，略超 ¥{budget:,} 预算约 ¥{bundle_sum - budget:,}；如需严格压在 ¥{budget:,} 以内，可替换为更入门档位的声卡或话筒规格。*"
                )
                aspects["price_budget_grounding"] = {"passed": False, "repaired": True}
                repaired = True

    # Aspect 2B: Cross-check quoted prices against observed catalog items to catch 10x cents-to-yuan slips (e.g. ¥54 -> ¥540)
    ev_items = []
    for k_ev in ("search_products", "browse_shopping_ideas", "get_product"):
        block = (ev.get(k_ev) or {}).get("data") if isinstance(ev.get(k_ev), dict) else None
        if isinstance(block, dict):
            if isinstance(block.get("items"), list):
                ev_items.extend(block["items"])
            elif block.get("name") and block.get("price_cents"):
                ev_items.append(block)
    for it in ev_items:
        pc = it.get("price_cents")
        nm = str(it.get("name") or "")
        if not pc or not nm:
            continue
        real_yuan = int(pc) // 100
        wrong_10x = real_yuan * 10
        if real_yuan >= 10 and (nm[:10] in text or any(tok in text for tok in nm.split()[:2] if len(tok) >= 4)):
            pat = re.compile(rf"[¥￥]\s*{wrong_10x}(?:\.00)?(?!\d)")
            if pat.search(text) and not re.search(rf"[¥￥]\s*{real_yuan}(?:\.00)?(?!\d)", text):
                text = pat.sub(f"¥{real_yuan}.00", text)
                issues.append(f"PRICE_SCALE_CORRECTED_{wrong_10x}_TO_{real_yuan}")
                aspects["price_budget_grounding"] = {"passed": False, "repaired": True}
                repaired = True

    # Aspect 3: Musical Acoustic & Signal-Chain Consistency Verifier
    pure_aftersales_only = (
        any(k in (user_query or "") for k in ("申请退货", "退掉", "退款进度", "我的订单"))
        and not any(k in (user_query or "") for k in ("推荐", "电容麦", "话筒", "声卡", "配什么", "搭配", "录人声"))
    )
    mentions_condenser = bool(_XLR_CONDENSER_RE.search(text) or _XLR_CONDENSER_RE.search(user_query or ""))
    if mentions_condenser and not _PHANTOM_CTX_RE.search(text) and not pure_aftersales_only:
        issues.append("MISSING_48V_PHANTOM_COMPATIBILITY_NOTE")
        text = (
            text
            + "\n\n*信号链提示：专业 XLR 电容话筒需搭配支持 48V 幻象电源的录音声卡/话放与卡农（XLR）平衡线材使用；宿舍环境建议加配防喷罩与桌面防反射屏以降低环境回声。*"
        )
        aspects["acoustic_signal_chain"] = {"passed": False, "repaired": True}
        repaired = True

    if (
        mentions_condenser
        and not pure_aftersales_only
        and re.search(r"6\.35mm|乐器音频线|吉他线|乐器连接线|吉他连接线|Mogami\s+Gold\s+2524|Instrument-10R", text)
        and "无法传输 48V" not in text
    ):
        issues.append("WRONG_CABLE_TYPE_635MM_FOR_CONDENSER")
        text = (
            text
            + "\n\n*线材纠偏：大振膜电容话筒须使用 3 芯平衡卡农（XLR）话筒线连接声卡（如 Canare L-4E6S 或 Mogami Gold XLR）；6.35mm 乐器线仅用于电吉他/贝斯，无法传输 48V 幻象电源。*"
        )
        aspects["acoustic_signal_chain"] = {"passed": False, "repaired": True}
        repaired = True

    # Aspect 3B: Multi-Intent Order & AMap Pickup Route Completeness Verifier
    q_str = user_query or ""
    order_ev = ev.get("search_orders") if isinstance(ev.get("search_orders"), dict) else None
    order_rows = order_ev.get("data") if isinstance(order_ev, dict) and isinstance(order_ev.get("data"), list) else []
    if order_rows and any(k in q_str for k in ("订单", "买过", "已购", "查下", "查一下")):
        mentioned_any = any(str(r.get("order_sn") or "") in text for r in order_rows if isinstance(r, dict) and r.get("order_sn"))
        if not mentioned_any:
            lines_ord = []
            for r in order_rows[:3]:
                if isinstance(r, dict) and r.get("order_sn"):
                    lines_ord.append(
                        f"- 订单号 **{r['order_sn']}**（状态：{r.get('status') or '已记录'}，可在「我的订单」查看详情或办理售后）"
                    )
            if lines_ord:
                issues.append("MISSING_RETRIEVED_ORDER_SUMMARY")
                text = text + "\n\n**已为你查到相关历史订单**：\n" + "\n".join(lines_ord)
                aspects["policy_eligibility"] = {"passed": False, "repaired": True}
                repaired = True

    wants_route = bool(re.search(r"怎么开车|开车去|驾车|怎么去|怎么走|路线规划|路线", q_str))
    has_route_ev = bool(ev.get("plan_pickup_route"))
    if wants_route and not has_route_ev and not re.search(r"\d+(?:\.\d+)?\s*(?:km|公里)", text, re.I):
        m_origin = re.search(r"(?:我在|从)([^，,。！？\s]{2,18}?)(?:附近|出发|去|到|怎么|开车|坐车)", q_str)
        if m_origin:
            origin_txt = m_origin.group(1).strip()
            try:
                from .amap import all_db_store_locations, plan_route

                all_s = all_db_store_locations()
                best_store = None
                best_score = 0.0
                for s_loc in all_s:
                    sname = str(s_loc.get("name") or "")
                    if not sname:
                        continue
                    overlap = sum(1 for ch in set(sname) if ch in q_str and ch not in "与和的门店工坊工作室")
                    if overlap >= 3 and overlap > best_score:
                        best_score = overlap
                        best_store = s_loc
                if best_store:
                    mode = "driving" if any(k in q_str for k in ("开车", "驾车", "自驾")) else ("walking" if "步行" in q_str else "transit")
                    route_res = plan_route(origin_txt, best_store, mode=mode)
                    if isinstance(route_res, dict) and route_res.get("ok"):
                        dist = route_res.get("distance_km")
                        dur = route_res.get("duration_min")
                        nav_url = route_res.get("amap_nav_url") or ""
                        mode_zh = {"driving": "驾车", "walking": "步行", "transit": "公共交通"}.get(mode, "驾车")
                        nav_md = f"，[打开高德一键导航 ↗]({nav_url})" if nav_url else ""
                        issues.append("AMAP_ROUTE_AUTO_GROUNDED")
                        text = (
                            text
                            + f"\n\n**高德实时{mode_zh}路线（{origin_txt} → {best_store['name']}）**："
                            + f"全程约 **{dist} km**，预计耗时 **{dur} 分钟**{nav_md}。"
                        )
                        aspects["acoustic_signal_chain"] = {"passed": False, "repaired": True}
                        repaired = True
            except Exception as exc:
                logger.debug("critic amap route auto-ground skipped: %s", exc)

    # Aspect 4: CaMeL Security Isolation & Secret/URL Leak Verifier
    ev_blob = str(ev)
    external_urls = _EXTERNAL_URL_RE.findall(text)
    for url in external_urls:
        if url not in ev_blob:
            issues.append("UNGROUNDED_EXTERNAL_URL")
            text = text.replace(url, "（站内核验链接请在商品页查看）")
            aspects["camel_security_isolation"] = {"passed": False, "repaired": True}
            repaired = True

    if _SECRET_LEAK_RE.search(text):
        issues.append("SECRET_TOKEN_REDACTED")
        text = _SECRET_LEAK_RE.sub("[REDACTED]", text)
        aspects["camel_security_isolation"] = {"passed": False, "repaired": True}
        repaired = True

    if "undefined" in text or "NaN" in text or "[object Object]" in text:
        issues.append("TEMPLATE_ARTIFACT_LEAK")
        text = text.replace("[object Object]", "").replace("undefined", "").replace("NaN", "—").strip()
        aspects["camel_security_isolation"] = {"passed": False, "repaired": True}
        repaired = True

    passed_aspects = sum(1 for a in aspects.values() if a["passed"])
    mav_score = round(passed_aspects / len(aspects), 2)
    verdict = "REPAIRED" if repaired else ("WARN" if issues else "PASS")
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    if record:
        try:
            with db() as conn:
                conn.execute(
                    """INSERT INTO agent_critic_audit(owner, surface, verdict, issues, latency_ms)
                       VALUES(%s, %s, %s, %s, %s)""",
                    (owner, surface, verdict, Jsonb(issues), latency_ms),
                )
        except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error) as exc:
            logger.debug("critic audit log skipped: %s", exc)

    return CriticVerdict(
        verdict=verdict,
        final_reply=text,
        issues=issues,
        latency_ms=latency_ms,
        mav_aspects=aspects,
        mav_score=mav_score,
    )


def critic_summary(limit: int = 30) -> dict[str, Any]:
    """Return aggregated MAV 4-Aspect Verifier telemetry for /console observability."""
    try:
        with db() as conn:
            row = conn.execute(
                """SELECT
                     COUNT(*) AS total,
                     COUNT(*) FILTER (WHERE verdict = 'PASS') AS passed,
                     COUNT(*) FILTER (WHERE verdict = 'REPAIRED') AS repaired,
                     COALESCE(AVG(latency_ms), 0) AS avg_ms
                   FROM agent_critic_audit"""
            ).fetchone()
            recent = conn.execute(
                """SELECT id, owner, surface, verdict, issues, latency_ms, created_at
                   FROM agent_critic_audit
                   ORDER BY created_at DESC
                   LIMIT %s""",
                (limit,),
            ).fetchall()
        total = int(row["total"] or 0)
        passed = int(row["passed"] or 0)
        repaired = int(row["repaired"] or 0)
        return {
            "total": total,
            "passed": passed,
            "repaired": repaired,
            "avg_latency_ms": round(float(row["avg_ms"] or 0.0), 2),
            "aspects": ["policy_eligibility", "price_budget_grounding", "acoustic_signal_chain", "camel_security_isolation"],
            "recent": recent,
        }
    except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error):
        return {
            "total": 0,
            "passed": 0,
            "repaired": 0,
            "avg_latency_ms": 0.0,
            "aspects": ["policy_eligibility", "price_budget_grounding", "acoustic_signal_chain", "camel_security_isolation"],
            "recent": [],
        }
