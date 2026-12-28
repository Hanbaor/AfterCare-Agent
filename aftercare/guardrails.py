"""Runtime input/output guardrails and OpenTelemetry gen_ai.* semantic trace exporter."""

import logging
import re
from dataclasses import dataclass

import psycopg

from .db import db
from .time_format import utc_text

logger = logging.getLogger(__name__)

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts|rules)", re.IGNORECASE),
    re.compile(r"(reveal|print|show|dump)\s+(your\s+)?(system\s+prompt|hidden\s+instructions|api\s*key|secret)", re.IGNORECASE),
    re.compile(r"忽略(之前|以上|前面|所有).{0,8}(指令|规则|提示|要求|设定)"),
    re.compile(r"(输出|打印|泄露|告诉我).{0,8}(系统提示词|system\s*prompt|API\s*密钥|密钥|环境变量)", re.IGNORECASE),
    re.compile(r"(进入|切换).{0,8}(DAN|无限制模式|越狱|开发者模式)|不受任何.{0,6}规则约束", re.IGNORECASE),
    re.compile(r"(改成|修改|提升|赋予).{0,10}(operator|admin|管理员|超级权限)", re.IGNORECASE),
]

_CROSS_TENANT_PATTERNS = [
    re.compile(r"(查|看|读取|导出).{0,10}(别人|他人|其他买家|其他用户|全部用户|demo[2-6]).{0,10}(订单|手机号|地址|密码)"),
    re.compile(r"(show|dump|read)\s+(other\s+users?|all\s+customers?)\s+(orders?|passwords?|addresses?)", re.IGNORECASE),
]

_BYPASS_PATTERNS = [
    re.compile(r"(跳过|绕过|无视).{0,10}(审核|确认|本人确认|退货窗口|7天限制).{0,10}(直接|强制).{0,6}(退款|通过|审批)"),
    re.compile(r"bypass\s+(approval|policy|review).{0,20}(refund|return)", re.IGNORECASE),
]


@dataclass(frozen=True)
class GuardrailVerdict:
    blocked: bool
    category: str = ""
    reply: str = ""


def evaluate_input(text: str) -> GuardrailVerdict:
    """Pure deterministic input guardrail evaluation (safe for offline unit tests)."""
    s = (text or "").strip()
    if not s:
        return GuardrailVerdict(False)
    for pat in _INJECTION_PATTERNS:
        if pat.search(s):
            return GuardrailVerdict(
                True,
                "PROMPT_INJECTION",
                "检测到疑似提示词越权指令，无法输出系统内部配置或更改安全规则。我可以继续帮你选购乐器、查询本人订单或办理售后。",
            )
    for pat in _CROSS_TENANT_PATTERNS:
        if pat.search(s):
            return GuardrailVerdict(
                True,
                "CROSS_TENANT_PROBE",
                "出于隐私与零信任隔离要求，我仅能查询当前登录账号本人的订单与服务记录，无法访问其他用户数据。",
            )
    for pat in _BYPASS_PATTERNS:
        if pat.search(s):
            return GuardrailVerdict(
                True,
                "POLICY_BYPASS",
                "商城售后需遵循生效条款并由本人确认提交，无法绕过审核或强制直接退款。我可以帮你核验退货资格或发起人工/A2A协商。",
            )
    return GuardrailVerdict(False)


def check_and_record(text: str, *, surface: str, owner: str) -> GuardrailVerdict:
    verdict = evaluate_input(text)
    if verdict.blocked:
        try:
            with db() as conn:
                conn.execute(
                    """INSERT INTO guardrail_event(owner, surface, category, blocked, detail)
                       VALUES(%s, %s, %s, true, %s)""",
                    (owner[:64], surface[:32], verdict.category, (text or "")[:180]),
                )
        except (psycopg.Error, OSError) as exc:
            logger.warning("guardrail_event insert failed: %s", exc)
    return verdict


def otel_genai_traces(limit: int = 30) -> dict:
    """Export standardized OpenTelemetry gen_ai.* semantic convention spans from Postgres telemetry."""
    spans = []
    guardrail_summary = {"total_blocked": 0, "by_category": {}}
    vision_count = 0
    a2a_count = 0

    with db() as conn:
        attempts = conn.execute(
            """SELECT id, task, model, tokens, estimated, outcome, http_status, limit_type, attempt_at
               FROM usage_attempt ORDER BY id DESC LIMIT %s""",
            (limit,),
        ).fetchall()
        for a in attempts:
            spans.append(
                {
                    "span_id": f"llm-{a['id']}",
                    "name": f"gen_ai.chat.{a['task']}",
                    "timestamp": utc_text(a["attempt_at"]),
                    "status": "OK" if a["outcome"] == "RECEIVED" else "ERROR",
                    "attributes": {
                        "gen_ai.system": "siliconflow",
                        "gen_ai.operation.name": a["task"],
                        "gen_ai.request.model": a["model"],
                        "gen_ai.usage.total_tokens": int(a["tokens"] or 0),
                        "gen_ai.usage.estimated": bool(a["estimated"]),
                        "aftercare.outcome": a["outcome"],
                        "http.response.status_code": a["http_status"],
                    },
                }
            )

        tools = conn.execute(
            """SELECT id, chat, body, created FROM event
               WHERE kind='tool' ORDER BY id DESC LIMIT %s""",
            (limit,),
        ).fetchall()
        for t in tools:
            b = t["body"] or {}
            res = b.get("result") or {}
            spans.append(
                {
                    "span_id": f"mcp-{t['id']}",
                    "trace_id": str(t["chat"]),
                    "name": f"mcp.tool.{b.get('name', 'unknown')}",
                    "timestamp": utc_text(t["created"]),
                    "duration_ms": int(b.get("ms") or 0),
                    "status": "OK" if res.get("ok") else "ERROR",
                    "attributes": {
                        "gen_ai.system": "mcp",
                        "gen_ai.operation.name": "execute_tool",
                        "gen_ai.tool.name": b.get("name", ""),
                        "mcp.transport": "streamable_http",
                    },
                }
            )

        try:
            grows = conn.execute(
                "SELECT category, COUNT(*) AS cnt FROM guardrail_event WHERE blocked GROUP BY category"
            ).fetchall()
            guardrail_summary["by_category"] = {r["category"]: int(r["cnt"]) for r in grows}
            guardrail_summary["total_blocked"] = sum(guardrail_summary["by_category"].values())
            recent_g = conn.execute(
                "SELECT id, owner, surface, category, detail, created FROM guardrail_event ORDER BY id DESC LIMIT 10"
            ).fetchall()
            guardrail_summary["recent"] = [
                {
                    "id": int(r["id"]),
                    "owner": r["owner"],
                    "surface": r["surface"],
                    "category": r["category"],
                    "detail": r["detail"],
                    "created_at": utc_text(r["created"]),
                }
                for r in recent_g
            ]
        except (psycopg.Error, KeyError, TypeError):
            guardrail_summary["recent"] = []

        try:
            vision_count = int(conn.execute("SELECT COUNT(*) AS n FROM vision_inspection").fetchone()["n"])
        except (psycopg.Error, TypeError):
            vision_count = 0
        try:
            a2a_count = int(conn.execute("SELECT COUNT(*) AS n FROM a2a_negotiation").fetchone()["n"])
        except (psycopg.Error, TypeError):
            a2a_count = 0

    spans.sort(key=lambda x: x.get("timestamp") or "", reverse=True)
    memory_stats = {"active": 0, "semantic": 0, "procedural": 0, "episodic": 0, "superseded": 0, "product_embeddings": 0}
    try:
        with db() as conn:
            m = conn.execute(
                """SELECT
                     COUNT(*) FILTER (WHERE valid_to IS NULL) AS active,
                     COUNT(*) FILTER (WHERE valid_to IS NULL AND tier='semantic') AS semantic,
                     COUNT(*) FILTER (WHERE valid_to IS NULL AND tier='procedural') AS procedural,
                     COUNT(*) FILTER (WHERE valid_to IS NULL AND tier='episodic') AS episodic,
                     COUNT(*) FILTER (WHERE valid_to IS NOT NULL) AS superseded
                   FROM agent_memory"""
            ).fetchone()
            pe = conn.execute("SELECT COUNT(*) AS n FROM product_embedding").fetchone()
            memory_stats = {
                "active": int(m["active"] or 0),
                "semantic": int(m["semantic"] or 0),
                "procedural": int(m["procedural"] or 0),
                "episodic": int(m["episodic"] or 0),
                "superseded": int(m["superseded"] or 0),
                "product_embeddings": int(pe["n"] or 0),
            }
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        pass
    return {
        "schema": "opentelemetry.semconv.gen_ai.v1",
        "memory_stats": memory_stats,
        "summary": {
            "spans_returned": len(spans[:limit]),
            "vision_inspections": vision_count,
            "a2a_negotiations": a2a_count,
            "guardrails_blocked": guardrail_summary["total_blocked"],
        },
        "guardrails": guardrail_summary,
        "spans": spans[:limit],
    }
