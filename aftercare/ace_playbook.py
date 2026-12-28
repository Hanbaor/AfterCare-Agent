"""ACE (Agentic Context Engineering) Evolving Playbook + Letta-Style Sleep-Time Compute."""

from __future__ import annotations

import logging
import time
from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from . import auth, gear_kg
from .db import db
from .time_format import utc_text

logger = logging.getLogger(__name__)
router = APIRouter(tags=["ace-playbook"])
def _require_operator(user: Annotated[dict, Depends(auth.session)]) -> dict:
    if user.get("role") != "operator":
        raise HTTPException(403, "需要运营管理员权限")
    return user


OperatorUser = Annotated[dict, Depends(_require_operator)]

SEED_PLAYBOOK_RULES: list[tuple[str, str, str, str, str]] = [
    (
        "buyer",
        "budget_grounding",
        "buyer:strict_budget_respect",
        "当乐手明确提出预算上限时，推荐型号应优先严格控制在预算以内；若仅存在略超预算的旗舰升级款，必须明确标注差价并同步给出预算内平替。",
        "由 Critic 预算漂移自检与历史导购反馈沉淀",
    ),
    (
        "buyer",
        "acoustic_care",
        "buyer:solid_wood_humidity_tip",
        "推荐全单实木吉他、小提琴、大提琴、古筝或古琴时，主动提醒保持 45%–50% RH 湿度并在冬季收货后静置 2 小时再开箱调音。",
        "结合高德湿度气象接口与资深乐手已购评价提炼",
    ),
    (
        "buyer",
        "after_sales_honesty",
        "buyer:honest_refund_boundary",
        "提交退货申请仅代表登记受理，绝不能承诺款项已到账或跳过 7 天窗口；必须引导用户在确认页核对商品、原因与参考金额后本人确认。",
        "依据 CC Shop P01-1 / P02-1 / P03-1 生效条款与 Critic 守则",
    ),
    (
        "buyer",
        "o2o_discovery",
        "buyer:suggest_trial_for_high_ticket",
        "当买家咨询万元以上高客单乐器（如美产旗舰吉他、交响铜管、古琴、母带监听）时，主动提示可点击「预约到店试音」前往线下认证体验馆试奏。",
        "基于 O2O 门店试音转化闭环总结",
    ),
    (
        "buyer",
        "signal_chain_compat",
        "buyer:signal_chain_completeness",
        "推荐电容话筒、无源箱头或裸机硬件时，利用 HippoRAG 2 图谱主动核对是否缺少 48V 声卡、封闭监听耳机或隔离电源，避免买回家无法直接出声。",
        "源自 HippoRAG 2 信号链兼容图谱最佳实践",
    ),
    (
        "merchant",
        "inventory_ops",
        "merchant:prioritize_low_stock_with_watchers",
        "起草补货方案时，优先将「库存 ≤ 3 件」且存在「买家降价/到货订阅」或「即将到店试音」的 SKU 排在第一优先级。",
        "由商家 AI 需求雷达跨角色信号融合沉淀",
    ),
    (
        "merchant",
        "after_sales_sop",
        "merchant:a2a_evidence_first",
        "处理 A2A 售后协商与买家退货时，先核验序列号、外观照片与 AP2 授权凭证，再给出折让换新或标准退货方案，保障买卖双方零纠纷。",
        "源自商户 A2A 与 AP2 履约复盘经验",
    ),
    (
        "merchant",
        "fulfillment_quality",
        "merchant:pre_ship_setup_note",
        "发运弦乐与木管乐器前，提醒技师完成出厂弦距/音准微调，并在双层防震箱内附带当季湿度提示卡与高德物流时效说明。",
        "依据 600+ 乐手五星好评高频关键词总结",
    ),
]


class VoteBody(BaseModel):
    direction: Literal["helpful", "harmful"]


def ensure_seed_playbook() -> int:
    """Idempotently seed baseline ACE Playbook rules if missing."""
    inserted = 0
    with db() as c:
        for scope, category, rule_key, rule_text, evidence in SEED_PLAYBOOK_RULES:
            row = c.execute(
                """INSERT INTO ace_playbook_rule(scope, category, rule_key, rule_text, evidence_summary, helpful_count)
                   VALUES(%s, %s, %s, %s, %s, 3)
                   ON CONFLICT (rule_key) DO NOTHING
                   RETURNING id""",
                (scope, category, rule_key, rule_text, evidence),
            ).fetchone()
            if row:
                inserted += 1
    return inserted


def get_active_playbook_rules(scope: str = "buyer", limit: int = 5) -> list[dict[str, Any]]:
    """Fetch top-ranked active ACE Playbook rules for context injection."""
    try:
        with db() as c:
            rows = c.execute(
                """SELECT id, scope, category, rule_key, rule_text, evidence_summary,
                          helpful_count, harmful_count, version, updated_at
                   FROM ace_playbook_rule
                   WHERE scope = %s AND active = TRUE
                   ORDER BY (helpful_count - harmful_count) DESC, updated_at DESC
                   LIMIT %s""",
                (scope, limit),
            ).fetchall()
        return [
            {
                "id": str(r["id"]),
                "scope": r["scope"],
                "category": r["category"],
                "rule_key": r["rule_key"],
                "rule_text": r["rule_text"],
                "evidence_summary": r["evidence_summary"],
                "helpful_count": int(r["helpful_count"]),
                "harmful_count": int(r["harmful_count"]),
                "version": int(r["version"]),
                "updated_at": utc_text(r["updated_at"]),
            }
            for r in rows
        ]
    except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error):
        return []


def format_playbook_prompt(scope: str = "buyer", limit: int = 4) -> str:
    """Render top ACE evolving Playbook bullets cleanly for Buyer or Merchant system context."""
    rules = get_active_playbook_rules(scope=scope, limit=limit)
    if not rules:
        return ""
    lines = ["【ACE 自进化领域策略库（优先遵循）】"]
    for i, r in enumerate(rules, start=1):
        lines.append(f"{i}. [{r['category']}] {r['rule_text']}")
    return "\n".join(lines)


def run_sleep_time_compute(trigger: str = "manual") -> dict[str, Any]:
    """Letta-inspired Sleep-Time Compute: analyze live signals, evolve ACE Playbook, prune stale rules & sync KG."""
    t0 = time.perf_counter()
    ensure_seed_playbook()

    signals_analyzed = 0
    rules_added = 0
    rules_pruned = 0

    # 1. Refresh HippoRAG 2 Musical Gear Knowledge Graph during sleep cycle
    kg_res = gear_kg.sync_gear_knowledge_graph()
    kg_edges = int(kg_res.get("edges_synced") or 0)

    with db() as c:
        # 2. Analyze live platform signals (Critic repairs, Watch demand, O2O trials, Reviews, Memory)
        critic_cnt = int(c.execute("SELECT COUNT(*) AS n FROM agent_critic_audit").fetchone()["n"] or 0)
        watch_cnt = int(c.execute("SELECT COUNT(*) AS n FROM price_stock_watch WHERE active=TRUE").fetchone()["n"] or 0)
        trial_cnt = int(c.execute("SELECT COUNT(*) AS n FROM store_trial_booking WHERE status='CONFIRMED'").fetchone()["n"] or 0)
        mem_cnt = int(c.execute("SELECT COUNT(*) AS n FROM agent_memory WHERE valid_to IS NULL").fetchone()["n"] or 0)
        rev_cnt = int(c.execute("SELECT COUNT(*) AS n FROM product_review").fetchone()["n"] or 0)
        signals_analyzed = critic_cnt + watch_cnt + trial_cnt + mem_cnt + rev_cnt

        # 3. Distill dynamic Playbook updates from live demand/trial/memory signals
        if watch_cnt > 0:
            res = c.execute(
                """INSERT INTO ace_playbook_rule(scope, category, rule_key, rule_text, evidence_summary, helpful_count)
                   VALUES('merchant', 'demand_radar', 'merchant:live_watch_conversion',
                          '监控到买家已对本店高价硬件开启降价/到货订阅，建议在 Copilot 运营简报中主动生成限时配件赠品或到店试听邀约以促成转化。',
                          %s, 2)
                   ON CONFLICT (rule_key) DO UPDATE SET
                     evidence_summary = EXCLUDED.evidence_summary,
                     helpful_count = ace_playbook_rule.helpful_count + 1,
                     version = ace_playbook_rule.version + 1,
                     active = TRUE,
                     updated_at = now()
                   RETURNING (xmax = 0) AS inserted""",
                (f"Sleep-Time Compute 聚合 {watch_cnt} 条活跃订阅信号自动演化",),
            ).fetchone()
            if res and res["inserted"]:
                rules_added += 1

        if trial_cnt > 0:
            res = c.execute(
                """INSERT INTO ace_playbook_rule(scope, category, rule_key, rule_text, evidence_summary, helpful_count)
                   VALUES('merchant', 'o2o_readiness', 'merchant:live_trial_prep',
                          '当前有已确认的线下到店试音预约，商家 Copilot 每日开店简报应优先提醒提前备琴、校音并准备同价位 1–2 款对比型号。',
                          %s, 2)
                   ON CONFLICT (rule_key) DO UPDATE SET
                     evidence_summary = EXCLUDED.evidence_summary,
                     helpful_count = ace_playbook_rule.helpful_count + 1,
                     version = ace_playbook_rule.version + 1,
                     active = TRUE,
                     updated_at = now()
                   RETURNING (xmax = 0) AS inserted""",
                (f"Sleep-Time Compute 聚合 {trial_cnt} 笔待履约试音预约自动演化",),
            ).fetchone()
            if res and res["inserted"]:
                rules_added += 1

        # 4. Anti-Context-Rot Pruning: deactivate rules with net negative feedback (harmful >= helpful + 3)
        pruned_rows = c.execute(
            """UPDATE ace_playbook_rule
               SET active = FALSE, updated_at = now()
               WHERE active = TRUE AND harmful_count >= helpful_count + 3
               RETURNING id"""
        ).fetchall()
        rules_pruned = len(pruned_rows)

        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        summary = (
            f"分析 {signals_analyzed} 条实时信号（评价 {rev_cnt} · 记忆 {mem_cnt} · 试音 {trial_cnt} · 订阅 {watch_cnt} · Critic {critic_cnt}），"
            f"同步 HippoRAG 2 图谱 {kg_edges} 条关系边，新增策略 {rules_added} 条、修剪低效规则 {rules_pruned} 条。"
        )
        run_row = c.execute(
            """INSERT INTO sleep_compute_run(trigger_source, signals_analyzed, rules_added, rules_pruned, kg_edges_synced, summary, elapsed_ms)
               VALUES(%s, %s, %s, %s, %s, %s, %s)
               RETURNING id, created_at""",
            (trigger, signals_analyzed, rules_added, rules_pruned, kg_edges, summary, elapsed_ms),
        ).fetchone()

    return {
        "ok": True,
        "run_id": str(run_row["id"]),
        "created_at": utc_text(run_row["created_at"]),
        "signals_analyzed": signals_analyzed,
        "rules_added": rules_added,
        "rules_pruned": rules_pruned,
        "kg_edges_synced": kg_edges,
        "elapsed_ms": elapsed_ms,
        "summary": summary,
    }


@router.get("/api/ops/ace-playbook")
def ops_list_playbook(u: OperatorUser):
    ensure_seed_playbook()
    with db() as c:
        rules = c.execute(
            """SELECT id, scope, category, rule_key, rule_text, evidence_summary,
                      helpful_count, harmful_count, version, active, updated_at
               FROM ace_playbook_rule
               ORDER BY active DESC, scope ASC, (helpful_count - harmful_count) DESC"""
        ).fetchall()
        runs = c.execute(
            """SELECT id, trigger_source, signals_analyzed, rules_added, rules_pruned,
                      kg_edges_synced, summary, elapsed_ms, created_at
               FROM sleep_compute_run
               ORDER BY created_at DESC LIMIT 5"""
        ).fetchall()
    return {
        "rules": [
            {
                "id": str(r["id"]),
                "scope": r["scope"],
                "category": r["category"],
                "rule_key": r["rule_key"],
                "rule_text": r["rule_text"],
                "evidence_summary": r["evidence_summary"],
                "helpful_count": int(r["helpful_count"]),
                "harmful_count": int(r["harmful_count"]),
                "version": int(r["version"]),
                "active": bool(r["active"]),
                "updated_at": utc_text(r["updated_at"]),
            }
            for r in rules
        ],
        "recent_sleep_runs": [
            {
                "id": str(x["id"]),
                "trigger_source": x["trigger_source"],
                "signals_analyzed": int(x["signals_analyzed"]),
                "rules_added": int(x["rules_added"]),
                "rules_pruned": int(x["rules_pruned"]),
                "kg_edges_synced": int(x["kg_edges_synced"]),
                "summary": x["summary"],
                "elapsed_ms": int(x["elapsed_ms"]),
                "created_at": utc_text(x["created_at"]),
            }
            for x in runs
        ],
    }


@router.post("/api/ops/ace-playbook/sleep-compute")
def ops_trigger_sleep_compute(u: OperatorUser):
    return run_sleep_time_compute(trigger=f"operator:{u['owner']}")


@router.post("/api/ops/ace-playbook/{rule_id}/vote")
def ops_vote_playbook(rule_id: UUID, body: VoteBody, u: OperatorUser):
    col = "helpful_count" if body.direction == "helpful" else "harmful_count"
    with db() as c:
        row = c.execute(
            f"""UPDATE ace_playbook_rule
                SET {col} = {col} + 1, updated_at = now()
                WHERE id = %s
                RETURNING id, helpful_count, harmful_count, active""",
            (rule_id,),
        ).fetchone()
    if not row:
        raise HTTPException(404, "策略规则不存在")
    return {
        "ok": True,
        "id": str(row["id"]),
        "helpful_count": int(row["helpful_count"]),
        "harmful_count": int(row["harmful_count"]),
        "active": bool(row["active"]),
    }
