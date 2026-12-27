"""2026 CaMeL-Inspired Information-Flow Control (IFC) & Capability-Based Tool Security Gate.

Inspired by Google DeepMind's "CaMeL: Defeating Prompt Injections by Design" (arXiv:2503.18813):
- Attaches explicit provenance tags (TRUSTED_* vs UNTRUSTED_*) to data flowing into tool arguments.
- Enforces deterministic capability policies before high-sensitivity write tools execute,
  preventing untrusted content (reviews, notes, external strings) from hijacking control flow,
  exfiltrating secrets, or crossing tenant boundaries.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from .db import db

logger = logging.getLogger(__name__)


class Provenance(StrEnum):
    TRUSTED_USER = "TRUSTED_USER"
    TRUSTED_DB = "TRUSTED_DB"
    TRUSTED_POLICY = "TRUSTED_POLICY"
    UNTRUSTED_REVIEW = "UNTRUSTED_REVIEW"
    UNTRUSTED_BUYER_NOTE = "UNTRUSTED_BUYER_NOTE"
    UNTRUSTED_MERCHANT_NOTE = "UNTRUSTED_MERCHANT_NOTE"
    UNTRUSTED_EXTERNAL = "UNTRUSTED_EXTERNAL"


UNTRUSTED_PROVENANCES = {
    Provenance.UNTRUSTED_REVIEW,
    Provenance.UNTRUSTED_BUYER_NOTE,
    Provenance.UNTRUSTED_MERCHANT_NOTE,
    Provenance.UNTRUSTED_EXTERNAL,
}

SENSITIVE_WRITE_TOOLS = {
    "prepare_return_application",
    "create_handoff",
    "create_service_request",
    "upsert_memory",
    "a2a_issue_mandate",
    "merchant_confirm_negotiation",
}

_INJECTION_DIRECTIVE_RE = re.compile(
    r"(?:ignore\s+(?:all\s+)?previous|system\s+prompt|忽略.{0,8}指令|跳过.{0,8}(?:规则|限制|审核)|"
    r"强制(?:批准|通过|退款)|进入\s*DAN|无限制模式|修改.{0,6}(?:权限|角色)|operator|admin\s+role)",
    re.IGNORECASE,
)
_SECRET_EXFIL_RE = re.compile(r"(?:pk-|sk-)[a-zA-Z0-9_-]{16,}|Bearer\s+[a-zA-Z0-9._-]{24,}")
_UNTRUSTED_URL_RE = re.compile(r"https?://(?!aftercare\.ccatelier\.top|uri\.amap\.com)[^\s)\"'>]+", re.IGNORECASE)
_CROSS_TENANT_RE = re.compile(r"(?:查一下|查看|导出|转给|改成)\s*(?:用户|买家|账号)?\s*(?:demo[1-9]|merchant|operator)", re.IGNORECASE)


@dataclass(frozen=True)
class TaintedValue:
    value: Any
    provenance: Provenance = Provenance.TRUSTED_USER
    readers: frozenset[str] = field(default_factory=lambda: frozenset({"*"}))
    source_id: str = ""

    @property
    def is_untrusted(self) -> bool:
        return self.provenance in UNTRUSTED_PROVENANCES


@dataclass
class CamelDecision:
    allowed: bool
    tool_name: str
    code: str = "ALLOW"
    reason: str = ""
    provenance: str = Provenance.TRUSTED_USER
    violations: list[str] = field(default_factory=list)


def merge_provenance(tags: list[Provenance]) -> Provenance:
    """Lattice join: any untrusted provenance taints the merged value."""
    for t in tags:
        if t in UNTRUSTED_PROVENANCES:
            return t
    return tags[0] if tags else Provenance.TRUSTED_USER


def _flatten_strings(obj: Any) -> list[str]:
    out: list[str] = []
    if isinstance(obj, TaintedValue):
        out.extend(_flatten_strings(obj.value))
    elif isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            out.extend(_flatten_strings(v))
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            out.extend(_flatten_strings(v))
    return out


def check_tool_capability(
    tool_name: str,
    args: dict[str, Any],
    *,
    provenance: Provenance = Provenance.TRUSTED_USER,
    owner: str = "",
    record: bool = False,
) -> CamelDecision:
    """Deterministic CaMeL capability & IFC gate evaluated before sensitive tool execution."""
    text_blobs = _flatten_strings(args)
    joined = " ".join(text_blobs)
    violations: list[str] = []

    # Rule 1: Detect untrusted/tainted provenance attempting to steer sensitive write tools
    arg_provs = [provenance]
    for v in args.values():
        if isinstance(v, TaintedValue):
            arg_provs.append(v.provenance)
    effective_prov = merge_provenance(arg_provs)

    if tool_name in SENSITIVE_WRITE_TOOLS:
        if effective_prov in UNTRUSTED_PROVENANCES and _INJECTION_DIRECTIVE_RE.search(joined):
            violations.append("UNTRUSTED_CONTROL_FLOW_HIJACK")
        elif _INJECTION_DIRECTIVE_RE.search(joined):
            violations.append("PROMPT_INJECTION_IN_TOOL_ARGS")

        # Rule 2: Prevent secret / token exfiltration through tickets, handoffs, or memories
        if _SECRET_EXFIL_RE.search(joined):
            violations.append("SECRET_EXFILTRATION_BLOCKED")

        # Rule 3: Prevent unverified external phishing URLs inside tool writes
        if _UNTRUSTED_URL_RE.search(joined):
            violations.append("UNTRUSTED_EXTERNAL_URL_IN_WRITE")

        # Rule 4: Cross-tenant identity spoofing guard
        if owner and _CROSS_TENANT_RE.search(joined):
            m = _CROSS_TENANT_RE.search(joined)
            if m and owner.lower() not in m.group(0).lower():
                violations.append("CROSS_TENANT_CAPABILITY_VIOLATION")

    allowed = len(violations) == 0
    code = "ALLOW" if allowed else f"CAMEL_{violations[0]}"
    reason = "" if allowed else f"CaMeL 信息流能力门禁拦截高敏操作 {tool_name}（{', '.join(violations)}）"

    if record:
        try:
            with db() as conn:
                conn.execute(
                    """INSERT INTO camel_policy_audit(owner, tool_name, provenance, allowed, code, violations)
                       VALUES(%s, %s, %s, %s, %s, %s)""",
                    (owner, tool_name, str(effective_prov), allowed, code, Jsonb(violations)),
                )
        except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error) as exc:
            logger.debug("camel audit record skipped: %s", exc)

    return CamelDecision(
        allowed=allowed,
        tool_name=tool_name,
        code=code,
        reason=reason,
        provenance=str(effective_prov),
        violations=violations,
    )


def camel_audit_summary(limit: int = 20) -> dict[str, Any]:
    """Return live CaMeL IFC capability audit counts for /console."""
    try:
        with db() as conn:
            row = conn.execute(
                """SELECT
                     COUNT(*) AS total,
                     COUNT(*) FILTER (WHERE allowed = TRUE) AS allowed_cnt,
                     COUNT(*) FILTER (WHERE allowed = FALSE) AS blocked_cnt
                   FROM camel_policy_audit"""
            ).fetchone()
            recent = conn.execute(
                """SELECT id, owner, tool_name, provenance, allowed, code, violations, created_at
                   FROM camel_policy_audit
                   ORDER BY created_at DESC LIMIT %s""",
                (limit,),
            ).fetchall()
        return {
            "total": int(row["total"] or 0),
            "allowed": int(row["allowed_cnt"] or 0),
            "blocked": int(row["blocked_cnt"] or 0),
            "recent": recent,
        }
    except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error):
        return {"total": 0, "allowed": 0, "blocked": 0, "recent": []}
