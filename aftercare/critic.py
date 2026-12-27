"""2026 Plan-Verify-Reflect Critic: deterministic pre-publication self-verification layer (<1ms)."""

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
_PRICE_MENTION_RE = re.compile(r"[¥￥]\s*(\d{1,3}(?:,\d{3})+|\d{3,6})(?:\.\d{1,2})?")


@dataclass
class CriticVerdict:
    verdict: str  # PASS | REPAIRED | WARN
    final_reply: str
    issues: list[str] = field(default_factory=list)
    latency_ms: float = 0.0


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
    """Audit assistant output before publication for grounding, policy honesty, and budget compliance."""
    t0 = time.perf_counter()
    text = (reply or "").strip()
    ev = evidence or {}
    issues: list[str] = []
    repaired = False

    if not text:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return CriticVerdict(verdict="PASS", final_reply=text, issues=[], latency_ms=latency_ms)

    # Check 1: Never claim a refund has already settled into the buyer's payment account
    if _FALSE_REFUND_SETTLED_RE.search(text):
        issues.append("UNGROUNDED_REFUND_SETTLEMENT_CLAIM")
        text = _FALSE_REFUND_SETTLED_RE.sub(
            "退货/售后申请已按规则提交登记（实际退款到账以商家收货验收与支付通道处理为准）",
            text,
        )
        repaired = True

    # Check 2: Strip ungrounded third-party external URLs not returned in evidence
    ev_blob = str(ev)
    external_urls = _EXTERNAL_URL_RE.findall(text)
    for url in external_urls:
        if url not in ev_blob:
            issues.append("UNGROUNDED_EXTERNAL_URL")
            text = text.replace(url, "（站内核验链接请在商品页查看）")
            repaired = True

    # Check 3: Budget ceiling alignment audit on shopping recommendations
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
                repaired = True

    # Check 4: Empty/broken placeholder leakage check
    if "undefined" in text or "NaN" in text or "[object Object]" in text:
        issues.append("TEMPLATE_ARTIFACT_LEAK")
        text = text.replace("[object Object]", "").replace("undefined", "").replace("NaN", "—").strip()
        repaired = True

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

    return CriticVerdict(verdict=verdict, final_reply=text, issues=issues, latency_ms=latency_ms)


def critic_summary(limit: int = 30) -> dict[str, Any]:
    """Return aggregated Critic self-verification telemetry for /console observability."""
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
            "recent": recent,
        }
    except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error):
        return {"total": 0, "passed": 0, "repaired": 0, "avg_latency_ms": 0.0, "recent": []}
