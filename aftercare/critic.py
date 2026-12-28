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
_XLR_CONDENSER_RE = re.compile(r"(?:U\s*87|TLM\s*10[23]|C414|NT1|大振膜电容|电容录音麦|电容话筒)", re.IGNORECASE)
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

    # Aspect 2: Price & Budget Grounding Verifier
    budget = extract_budget_ceiling_yuan(user_query)
    if budget is not None:
        mentioned_prices = [int(p.replace(",", "")) for p in _PRICE_MENTION_RE.findall(text)]
        if mentioned_prices and all(p > int(budget * 1.15) for p in mentioned_prices):
            issues.append(f"BUDGET_DRIFT_ABOVE_{budget}")
            if "预算" not in text[-80:]:
                text = (
                    text
                    + f"\n\n*注：以上部分型号略高于你提到的 ¥{budget:,} 预算，如需严格控制在 ¥{budget:,} 以内，我可以帮你筛选更贴近预算的在售规格。*"
                )
                aspects["price_budget_grounding"] = {"passed": False, "repaired": True}
                repaired = True

    # Aspect 3: Musical Acoustic & Signal-Chain Consistency Verifier
    if (
        _XLR_CONDENSER_RE.search(text)
        and not _PHANTOM_CTX_RE.search(text)
        and not any(k in (user_query or "") for k in ("退货", "退款", "订单", "政策"))
    ):
        issues.append("MISSING_48V_PHANTOM_COMPATIBILITY_NOTE")
        text = text + "\n\n*信号链提示：专业 XLR 电容话筒需搭配支持 48V 幻象电源的录音声卡或话放使用。*"
        aspects["acoustic_signal_chain"] = {"passed": False, "repaired": True}
        repaired = True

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
