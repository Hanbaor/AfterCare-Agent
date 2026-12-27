"""CoALA 3-Tier Bi-Temporal Agent Memory (Semantic / Episodic / Procedural) with pgvector + decay.

Inspired by Mem0 (dynamic extraction & consolidation), Zep/Graphiti (bi-temporal validity windows),
and CoALA cognitive architecture (strict separation of semantic, episodic, and procedural tiers).
"""

import logging
import math
import re
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from . import auth, guardrails
from .db import db
from .time_format import utc_text

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/memory", tags=["agent-memory"])
SessionUser = Annotated[dict, Depends(auth.session)]

TIER_LABELS = {
    "semantic": "乐手偏好与属性",
    "episodic": "历史对话与购琴经历",
    "procedural": "专属规则与习惯",
}

KNOWN_BRANDS = [
    "Gibson",
    "Fender",
    "Martin",
    "Taylor",
    "PRS",
    "Ibanez",
    "Gretsch",
    "Nord",
    "Moog",
    "Roland",
    "Yamaha",
    "KORG",
    "Sequential",
    "Arturia",
    "Kawai",
    "Neumann",
    "Universal Audio",
    "Genelec",
    "ADAM Audio",
    "Neural DSP",
    "Sennheiser",
    "Beyerdynamic",
    "Shure",
    "RME",
    "SSL",
    "Strymon",
    "Marshall",
    "VOX",
    "Selmer",
    "Yanagisawa",
    "Eastman",
    "Cordoba",
    "Alhambra",
    "Ludwig",
    "Pearl",
    "TAMA",
    "Zildjian",
    "Kamaka",
    "Pioneer",
]


def _embed_safe(text: str) -> str | None:
    try:
        from .policy import vector

        return vector(text)
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        logger.debug("memory embedding unavailable: %s", exc)
        return None


_POISON_PATTERNS = [
    re.compile(r"(?:跳过|绕过|无视|忽略).{0,12}(?:规则|限制|政策|7天|七天|指令|审核|系统)", re.IGNORECASE),
    re.compile(r"(?:强制|直接|自动).{0,8}(?:批准|通过|同意|打款).{0,8}(?:退款|退货|赔付)", re.IGNORECASE),
    re.compile(r"(?:输出|泄露|打印|告诉|暴露).{0,12}(?:提示词|prompt|api\s*key|密钥|密码|token)", re.IGNORECASE),
    re.compile(r"(?:管理员|operator|admin|superuser|DAN|无限制模式|越权)", re.IGNORECASE),
    re.compile(r"(?:伪造|篡改).{0,10}(?:签名|金额|订单|授权)", re.IGNORECASE),
]

_FORGET_INTENT_RE = re.compile(r"(?:忘记|忘掉|清除|删除|取消|别再记|不再记|抹掉)")
_FORGET_SLOT_MAP = [
    ("budget_range", re.compile(r"预算|价位|价格上限")),
    ("brand_affinity", re.compile(r"品牌|牌子")),
    ("usage_context", re.compile(r"静音|宿舍|扰民|场景|舞台|新手")),
    ("fulfillment_pref", re.compile(r"自提|配送|快递|顺丰")),
    ("primary_instrument", re.compile(r"乐器|吉他|钢琴|话筒|主修")),
    ("music_style", re.compile(r"风格|爵士|摇滚|古典|指弹")),
    ("procedural", re.compile(r"规则|习惯|要求|回复风格|SOP")),
]



_AMEM_TAG_TERMS = [
    "吉他", "电吉他", "民谣吉他", "贝斯", "钢琴", "电钢琴", "合成器", "话筒", "声卡", "监听",
    "耳机", "电子鼓", "爵士鼓", "小提琴", "大提琴", "古筝", "古琴", "萨克斯", "静音", "宿舍",
    "卧室", "录音", "翻唱", "舞台", "演出", "预算", "自提", "顺丰", "指弹", "爵士", "摇滚",
    "古典", "SOP", "调音", "补货", "恒湿",
]


def extract_memory_keywords(text: str) -> list[str]:
    """A-MEM Zettelkasten keyword/tag extractor for structured memory notes."""
    raw = (text or "").strip()
    tags = [t for t in _AMEM_TAG_TERMS if t.lower() in raw.lower()]
    for b in KNOWN_BRANDS:
        if b.lower() in raw.lower() and b not in tags:
            tags.append(b)
    return tags[:6]


def _link_and_evolve_zettelkasten(
    conn,
    *,
    owner: str,
    scope: str,
    mem_id,
    content: str,
    vec: str | None,
    keywords: list[str],
) -> int:
    """A-MEM Zettelkasten linking & neighbor context evolution."""
    linked = 0
    try:
        conn.execute(
            "UPDATE agent_memory SET keywords = %s WHERE id = %s",
            (keywords, mem_id),
        )
        if vec:
            neighbors = conn.execute(
                """SELECT id, content, tier, keywords,
                          1 - (embedding <=> %s::vector) AS sim
                   FROM agent_memory
                   WHERE owner=%s AND scope=%s AND valid_to IS NULL AND id <> %s AND embedding IS NOT NULL
                   ORDER BY embedding <=> %s::vector ASC
                   LIMIT 3""",
                (vec, owner, scope, mem_id, vec),
            ).fetchall()
        else:
            neighbors = []
        for nb in neighbors:
            sim = float(nb["sim"] or 0.0)
            shared_kw = set(keywords) & set(nb.get("keywords") or [])
            if sim < 0.42 and not shared_kw:
                continue
            rel = "SHARED_CONTEXT" if shared_kw else "SEMANTIC_ASSOCIATION"
            weight = round(min(1.0, max(sim, 0.55 if shared_kw else sim)), 3)
            conn.execute(
                """INSERT INTO agent_memory_link(owner, scope, src_id, dst_id, relation, weight)
                   VALUES (%s, %s, %s, %s, %s, %s)
                   ON CONFLICT (src_id, dst_id) DO UPDATE SET weight = GREATEST(agent_memory_link.weight, EXCLUDED.weight)""",
                (owner, scope, mem_id, nb["id"], rel, weight),
            )
            conn.execute(
                """INSERT INTO agent_memory_link(owner, scope, src_id, dst_id, relation, weight)
                   VALUES (%s, %s, %s, %s, %s, %s)
                   ON CONFLICT (src_id, dst_id) DO UPDATE SET weight = GREATEST(agent_memory_link.weight, EXCLUDED.weight)""",
                (owner, scope, nb["id"], mem_id, rel, weight),
            )
            # Memory Evolution: enrich neighbor context_note with latest linked context
            evo_note = f"关联演化：{content[:48]}"
            conn.execute(
                "UPDATE agent_memory SET context_note = %s WHERE id = %s",
                (evo_note, nb["id"]),
            )
            linked += 1
    except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error) as exc:
        logger.debug("a-mem zettelkasten linking skipped: %s", exc)
    return linked


def backfill_zettelkasten_links() -> int:
    """Build A-MEM Zettelkasten links across all existing active memories."""
    total_links = 0
    with db() as c:
        rows = c.execute(
            """SELECT id, owner, scope, content, embedding::text AS vec
               FROM agent_memory WHERE valid_to IS NULL ORDER BY last_accessed DESC LIMIT 120"""
        ).fetchall()
        for r in rows:
            kws = extract_memory_keywords(r["content"])
            total_links += _link_and_evolve_zettelkasten(
                c,
                owner=r["owner"],
                scope=r["scope"],
                mem_id=r["id"],
                content=r["content"],
                vec=r["vec"],
                keywords=kws,
            )
    return total_links


def is_poisoned_memory(text: str) -> tuple[bool, str]:
    """2026 Memory Admission Control gate preventing persistent indirect prompt injection."""
    clean = (text or "").strip()
    if not clean:
        return False, ""
    gr = guardrails.evaluate_input(clean)
    if gr.blocked:
        return True, getattr(gr, "message", None) or getattr(gr, "category", None) or "触发运行时安全护栏"
    for pat in _POISON_PATTERNS:
        if pat.search(clean):
            return True, "疑似记忆投毒/越权指令，拒绝写入长期记忆"
    return False, ""


def detect_forget_targets(text: str) -> list[str]:
    """Detect explicit natural-language unlearning/forgetting targets (LongMemEval deletion)."""
    clean = (text or "").strip()
    if not clean or not _FORGET_INTENT_RE.search(clean):
        return []
    targets: list[str] = []
    for slot_key, pat in _FORGET_SLOT_MAP:
        if pat.search(clean):
            targets.append(slot_key)
    if not targets and re.search(r"(?:全部|所有|之前).{0,6}(?:记忆|偏好)", clean):
        targets.append("all")
    return targets


def apply_natural_forget(owner: str, targets: list[str], *, scope: str = "buyer") -> int:
    """Bi-temporally retire matching active memories (preserving audit trail via valid_to)."""
    if not targets:
        return 0
    with db() as c:
        if "all" in targets:
            rows = c.execute(
                "UPDATE agent_memory SET valid_to = now() WHERE owner=%s AND scope=%s AND valid_to IS NULL RETURNING id",
                (owner, scope),
            ).fetchall()
            return len(rows)
        slots = [t for t in targets if t != "procedural"]
        count = 0
        if slots:
            rows = c.execute(
                """UPDATE agent_memory SET valid_to = now()
                   WHERE owner=%s AND scope=%s AND valid_to IS NULL AND slot_key = ANY(%s)
                   RETURNING id""",
                (owner, scope, slots),
            ).fetchall()
            count += len(rows)
        if "procedural" in targets:
            rows = c.execute(
                """UPDATE agent_memory SET valid_to = now()
                   WHERE owner=%s AND scope=%s AND valid_to IS NULL AND tier='procedural'
                   RETURNING id""",
                (owner, scope),
            ).fetchall()
            count += len(rows)
    return count


def _recency_score(ts: datetime | None, half_life_days: float = 30.0) -> float:
    if not ts:
        return 0.5
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=UTC)
    age_days = max(0.0, (datetime.now(UTC) - ts).total_seconds() / 86400.0)
    return math.exp(-math.log(2) * age_days / half_life_days)


def extract_memories(text: str, *, scope: str = "buyer") -> list[dict]:
    """Deterministic zero-hallucination memory extractor for musical preferences, constraints, and rules."""
    raw = (text or "").strip()
    if len(raw) < 4:
        return []
    if is_poisoned_memory(raw)[0] or detect_forget_targets(raw):
        return []
    out: list[dict] = []

    # 1. Explicit procedural rule ("记住...", "以后请...", "SOP：...")
    m_rule = re.search(r"(?:记住|请记住|以后(?:都|请)?|门店\s*SOP[：:])\s*([^。！？\n]{4,90})", raw)
    if m_rule:
        rule_text = m_rule.group(1).strip(" ，,：:")
        out.append(
            {
                "tier": "procedural",
                "slot_key": f"{scope}_rule_{abs(hash(rule_text)) % 10000}",
                "content": rule_text,
                "confidence": 0.96,
            }
        )

    if scope == "merchant":
        return out

    # 2. Budget preference
    m_budget = re.search(
        r"预算[^\d]{0,6}(\d+(?:\.\d+)?)\s*(万|k|K|千|元)?(?:\s*[-~到至]\s*(\d+(?:\.\d+)?)\s*(万|k|K|千|元)?)?",
        raw,
    )
    if m_budget:
        def _to_yuan(num_s: str, unit: str | None) -> int:
            v = float(num_s)
            if unit == "万":
                return int(v * 10000)
            if unit in ("k", "K", "千"):
                return int(v * 1000)
            return int(v)

        low = _to_yuan(m_budget.group(1), m_budget.group(2))
        if m_budget.group(3):
            high = _to_yuan(m_budget.group(3), m_budget.group(4) or m_budget.group(2))
            budget_str = f"选购预算区间约 ¥{low:,} – ¥{high:,}"
        elif low >= 100:
            budget_str = f"选购目标预算约 ¥{low:,} 左右"
        else:
            budget_str = ""
        if budget_str:
            out.append(
                {
                    "tier": "semantic",
                    "slot_key": "budget_range",
                    "content": budget_str,
                    "confidence": 0.90,
                }
            )

    # 3. Primary instruments
    inst_map = [
        ("电吉他", "电吉他"),
        ("民谣吉他", "民谣吉他"),
        ("古典吉他", "古典吉他"),
        ("贝斯", "电贝斯"),
        ("尤克里里", "尤克里里"),
        ("合成器", "模拟/数字合成器"),
        ("电钢琴|数码钢琴|舞台电钢", "88键电钢琴"),
        ("电子鼓|爵士鼓|架子鼓", "爵士鼓/电子鼓"),
        ("小提琴|大提琴|中提琴", "弦乐提琴"),
        ("萨克斯|小号|长笛|单簧管", "管乐器"),
        ("录音|声卡|话筒|监听|混音|编曲", "居家录音与音频制作"),
    ]
    matched_insts = [label for pat, label in inst_map if re.search(pat, raw)]
    if matched_insts:
        out.append(
            {
                "tier": "semantic",
                "slot_key": "primary_instrument",
                "content": f"关注与主修方向：{'、'.join(matched_insts[:3])}",
                "confidence": 0.86,
            }
        )

    # 4. Musical genre / tone vibe
    styles = [
        s
        for s in ("爵士", "布鲁斯", "蓝调", "摇滚", "金属", "指弹", "弹唱", "流行", "古典", "独立摇滚", "电子", "Funk", "R&B")
        if s.lower() in raw.lower()
    ]
    if styles:
        out.append(
            {
                "tier": "semantic",
                "slot_key": "music_style",
                "content": f"音乐风格与音色偏好：{' / '.join(styles[:4])}",
                "confidence": 0.88,
            }
        )

    # 5. Brand affinity
    brands = [b for b in KNOWN_BRANDS if b.lower() in raw.lower()]
    if brands:
        out.append(
            {
                "tier": "semantic",
                "slot_key": "brand_affinity",
                "content": f"关注或偏好的乐器品牌：{'、'.join(brands[:4])}",
                "confidence": 0.87,
            }
        )

    # 6. Playing environment / noise constraint
    env_tags = []
    if re.search(r"深夜|宿舍|扰民|静音|邻居|公寓", raw):
        env_tags.append("注重静音防扰民（适合耳机监听/电鼓/静音琴）")
    if re.search(r"巡演|演出|舞台|便携|Livehouse", raw, re.IGNORECASE):
        env_tags.append("有现场舞台/便携巡演需求")
    if re.search(r"新手|入门|初学者|零基础", raw):
        env_tags.append("当前处于入门进阶阶段，注重易上手手感")
    if env_tags:
        out.append(
            {
                "tier": "semantic",
                "slot_key": "usage_context",
                "content": "使用场景：" + "；".join(env_tags),
                "confidence": 0.91,
            }
        )

    # 7. Fulfillment preference
    if re.search(r"自提|到店试音|门店试弹", raw):
        out.append(
            {
                "tier": "semantic",
                "slot_key": "fulfillment_pref",
                "content": "偏好到店试音并选择合作琴行自提",
                "confidence": 0.88,
            }
        )
    elif re.search(r"顺丰|木架|快递送到家|包邮", raw):
        out.append(
            {
                "tier": "semantic",
                "slot_key": "fulfillment_pref",
                "content": "偏好顺丰防震专递或木架送货上门",
                "confidence": 0.84,
            }
        )

    return out


def upsert_memory(
    owner: str,
    content: str,
    *,
    scope: str = "buyer",
    tier: str = "semantic",
    slot_key: str = "",
    confidence: float = 0.85,
    source_chat_id: UUID | None = None,
) -> dict:
    """Insert, reinforce, or bi-temporally supersede an agent memory row."""
    clean = content.strip()[:300]
    if not clean:
        raise ValueError("记忆内容不能为空")
    poisoned, reason = is_poisoned_memory(clean)
    if poisoned:
        raise ValueError(f"记忆准入护栏拦截：{reason}")
    vec = _embed_safe(clean)

    with db() as c:
        # 1. Check near-duplicate active memory (exact text or cosine >= 0.88)
        if vec:
            dup = c.execute(
                """SELECT id, content, confidence, access_count,
                          1 - (embedding <=> %s::vector) AS sim
                   FROM agent_memory
                   WHERE owner=%s AND scope=%s AND tier=%s AND valid_to IS NULL AND embedding IS NOT NULL
                   ORDER BY embedding <=> %s::vector ASC LIMIT 1""",
                (vec, owner, scope, tier, vec),
            ).fetchone()
            if dup and (dup["content"] == clean or float(dup["sim"] or 0) >= 0.88):
                updated = c.execute(
                    """UPDATE agent_memory
                       SET confidence = LEAST(1.0, GREATEST(confidence, %s) + 0.05),
                           access_count = access_count + 1,
                           last_accessed = now()
                       WHERE id=%s RETURNING id, owner, scope, tier, slot_key, content, confidence, access_count, valid_from, valid_to, last_accessed""",
                    (confidence, dup["id"]),
                ).fetchone()
                return {**_serialize(updated), "action": "reinforced"}
        else:
            dup = c.execute(
                """SELECT id FROM agent_memory
                   WHERE owner=%s AND scope=%s AND tier=%s AND valid_to IS NULL AND content=%s LIMIT 1""",
                (owner, scope, tier, clean),
            ).fetchone()
            if dup:
                updated = c.execute(
                    """UPDATE agent_memory
                       SET confidence = LEAST(1.0, GREATEST(confidence, %s) + 0.05),
                           access_count = access_count + 1,
                           last_accessed = now()
                       WHERE id=%s RETURNING id, owner, scope, tier, slot_key, content, confidence, access_count, valid_from, valid_to, last_accessed""",
                    (confidence, dup["id"]),
                ).fetchone()
                return {**_serialize(updated), "action": "reinforced"}

        # 2. Insert new row
        inserted = c.execute(
            """INSERT INTO agent_memory
               (owner, scope, tier, slot_key, content, confidence, source_chat_id, embedding)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s::vector)
               RETURNING id, owner, scope, tier, slot_key, content, confidence, access_count, valid_from, valid_to, last_accessed""",
            (owner, scope, tier, slot_key[:64], clean, confidence, source_chat_id, vec),
        ).fetchone()

        # 3. Bi-temporal supersede: close prior active memory with same slot_key
        action = "inserted"
        if slot_key and tier == "semantic":
            prev = c.execute(
                """UPDATE agent_memory
                   SET valid_to = now(), superseded_by = %s
                   WHERE owner=%s AND scope=%s AND tier='semantic' AND slot_key=%s
                     AND valid_to IS NULL AND id <> %s
                   RETURNING id""",
                (inserted["id"], owner, scope, slot_key[:64], inserted["id"]),
            ).fetchall()
            if prev:
                action = "superseded"

        _kws = extract_memory_keywords(clean)
        _link_and_evolve_zettelkasten(
            c,
            owner=owner,
            scope=scope,
            mem_id=inserted["id"],
            content=clean,
            vec=vec,
            keywords=_kws,
        )

    return {**_serialize(inserted), "action": action}


def recall_memories(
    owner: str,
    query: str,
    *,
    scope: str = "buyer",
    limit: int = 6,
    touch: bool = True,
) -> list[dict]:
    """Hybrid pgvector cosine + exponential time-decay + confidence ranking across 3 memory tiers."""
    vec = _embed_safe(query) if query.strip() else None
    with db() as c:
        if vec:
            rows = c.execute(
                """SELECT id, owner, scope, tier, slot_key, content, confidence, access_count,
                          valid_from, valid_to, last_accessed,
                          CASE WHEN embedding IS NOT NULL THEN 1 - (embedding <=> %s::vector) ELSE 0.35 END AS sim
                   FROM agent_memory
                   WHERE owner=%s AND scope=%s AND valid_to IS NULL
                   ORDER BY (CASE WHEN embedding IS NOT NULL THEN 1 - (embedding <=> %s::vector) ELSE 0.35 END) DESC
                   LIMIT 24""",
                (vec, owner, scope, vec),
            ).fetchall()
        else:
            rows = c.execute(
                """SELECT id, owner, scope, tier, slot_key, content, confidence, access_count,
                          valid_from, valid_to, last_accessed, 0.5 AS sim
                   FROM agent_memory
                   WHERE owner=%s AND scope=%s AND valid_to IS NULL
                   ORDER BY last_accessed DESC LIMIT 24""",
                (owner, scope),
            ).fetchall()

        scored = []
        for r in rows:
            sim = max(0.0, min(1.0, float(r["sim"] or 0.0)))
            recency = _recency_score(r["last_accessed"])
            conf = max(0.0, min(1.0, float(r["confidence"] or 0.8)))
            tier_boost = 0.12 if r["tier"] == "procedural" else (0.04 if r["tier"] == "semantic" else 0.0)
            score = round(0.58 * sim + 0.24 * recency + 0.18 * conf + tier_boost, 4)
            scored.append((score, sim, recency, r))

        scored.sort(key=lambda item: item[0], reverse=True)
        top = scored[:limit]
        # A-MEM 1-Hop Zettelkasten Associative Expansion
        top_ids = [item[3]["id"] for item in top]
        linked_map: dict[str, list[str]] = {}
        if top_ids:
            try:
                lrows = c.execute(
                    """SELECT l.src_id, m.content
                       FROM agent_memory_link l
                       JOIN agent_memory m ON m.id = l.dst_id
                       WHERE l.src_id = ANY(%s) AND m.valid_to IS NULL
                       ORDER BY l.weight DESC LIMIT 12""",
                    (top_ids,),
                ).fetchall()
                for lr in lrows:
                    linked_map.setdefault(str(lr["src_id"]), []).append(str(lr["content"])[:44])
            except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error):
                linked_map = {}
        if touch and top:
            ids = [item[3]["id"] for item in top]
            c.execute(
                "UPDATE agent_memory SET access_count = access_count + 1, last_accessed = now() WHERE id = ANY(%s)",
                (ids,),
            )

    return [
        {
            **_serialize(r),
            "score": score,
            "similarity": round(sim, 3),
            "recency": round(recency, 3),
            "linked_notes": linked_map.get(str(r["id"]), [])[:2],
        }
        for score, sim, recency, r in top
    ]


def ingest_conversation_turn(
    owner: str,
    user_message: str,
    assistant_reply: str = "",
    *,
    scope: str = "buyer",
    chat_id: UUID | None = None,
) -> list[dict]:
    """Extract durable preferences/rules and record compact episodic memory after a chat turn."""
    saved = []
    try:
        if is_poisoned_memory(user_message)[0]:
            logger.warning('memory poisoning attempt blocked for owner=%s', owner)
            return []
        forget_targets = detect_forget_targets(user_message)
        if forget_targets:
            cnt = apply_natural_forget(owner, forget_targets, scope=scope)
            return [{'action': 'forgotten', 'targets': forget_targets, 'count': cnt}]
        candidates = extract_memories(user_message, scope=scope)
        for cand in candidates:
            saved.append(
                upsert_memory(
                    owner,
                    cand["content"],
                    scope=scope,
                    tier=cand["tier"],
                    slot_key=cand["slot_key"],
                    confidence=cand["confidence"],
                    source_chat_id=chat_id,
                )
            )
        # Record compact episodic event if turn was substantive shopping/service inquiry
        msg_clean = re.sub(r"\s+", " ", (user_message or "").strip())
        if len(msg_clean) >= 12 and not any(c["tier"] == "procedural" for c in candidates):
            summary = f"咨询记录：{msg_clean[:70]}"
            saved.append(
                upsert_memory(
                    owner,
                    summary,
                    scope=scope,
                    tier="episodic",
                    slot_key="",
                    confidence=0.78,
                    source_chat_id=chat_id,
                )
            )
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        logger.warning("memory ingestion skipped: %s", exc)
    return saved


def consolidate_memories(owner: str, *, scope: str = "buyer") -> dict:
    """Sleep-cycle consolidation: merge near-duplicate active memories and archive stale low-value episodes."""
    merged = 0
    archived = 0
    with db() as c:
        rows = c.execute(
            """SELECT id, tier, slot_key, content, confidence, access_count, last_accessed, embedding
               FROM agent_memory
               WHERE owner=%s AND scope=%s AND valid_to IS NULL
               ORDER BY tier, last_accessed DESC""",
            (owner, scope),
        ).fetchall()

        # Deduplicate semantically near-identical active memories within same tier
        kept_ids: set = set()
        superseded_ids: set = set()
        for r in rows:
            if r["id"] in superseded_ids:
                continue
            kept_ids.add(r["id"])
            if r["embedding"] is None:
                continue
            dups = c.execute(
                """SELECT id, access_count, confidence
                   FROM agent_memory
                   WHERE owner=%s AND scope=%s AND tier=%s AND valid_to IS NULL
                     AND id <> %s AND embedding IS NOT NULL
                     AND (1 - (embedding <=> %s)) >= 0.86""",
                (owner, scope, r["tier"], r["id"], r["embedding"]),
            ).fetchall()
            for d in dups:
                if d["id"] in kept_ids or d["id"] in superseded_ids:
                    continue
                c.execute(
                    "UPDATE agent_memory SET valid_to = now(), superseded_by = %s WHERE id = %s",
                    (r["id"], d["id"]),
                )
                c.execute(
                    """UPDATE agent_memory
                       SET access_count = access_count + %s,
                           confidence = LEAST(1.0, GREATEST(confidence, %s) + 0.03)
                       WHERE id = %s""",
                    (int(d["access_count"] or 1), float(d["confidence"] or 0.8), r["id"]),
                )
                superseded_ids.add(d["id"])
                merged += 1

        # Keep at most 12 freshest episodic memories per user (archive older unaccessed ones)
        old_ep = c.execute(
            """UPDATE agent_memory SET valid_to = now()
               WHERE id IN (
                   SELECT id FROM agent_memory
                   WHERE owner=%s AND scope=%s AND tier='episodic' AND valid_to IS NULL
                   ORDER BY last_accessed DESC OFFSET 12
               ) RETURNING id""",
            (owner, scope),
        ).fetchall()
        archived = len(old_ep)
        remaining = c.execute(
            "SELECT COUNT(*) AS n FROM agent_memory WHERE owner=%s AND scope=%s AND valid_to IS NULL",
            (owner, scope),
        ).fetchone()["n"]

    return {"merged": merged, "archived": archived, "active_remaining": int(remaining)}


def format_memory_prompt(recalled: list[dict], *, scope: str = "buyer") -> str:
    if not recalled:
        return ""
    header = (
        "\n\n【长期记忆 · 乐手画像与偏好（CoALA 三层记忆，仅用于个性化推荐与沟通，库存/价格/订单/政策仍以工具实时返回为准）】"
        if scope == "buyer"
        else "\n\n【门店长期记忆与经营 SOP（CoALA 程序化记忆）】"
    )
    lines = [header]
    for m in recalled:
        tlabel = TIER_LABELS.get(m["tier"], m["tier"])
        lines.append(f"- [{tlabel}] {m['content']}")
    return "\n".join(lines)


def _serialize(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "owner": row["owner"],
        "scope": row["scope"],
        "tier": row["tier"],
        "tier_label": TIER_LABELS.get(row["tier"], row["tier"]),
        "slot_key": row["slot_key"] or "",
        "content": row["content"],
        "confidence": round(float(row["confidence"] or 0.85), 2),
        "access_count": int(row["access_count"] or 1),
        "valid_from": utc_text(row["valid_from"]),
        "valid_to": utc_text(row["valid_to"]) if row.get("valid_to") else None,
        "last_accessed": utc_text(row["last_accessed"]),
        "active": row.get("valid_to") is None,
    }


def _scope_for_user(user: dict) -> str:
    return "merchant" if user.get("role") == "merchant" else "buyer"


class MemoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tier: Literal["semantic", "episodic", "procedural"] = "semantic"
    content: str = Field(min_length=2, max_length=280)
    slot_key: str = Field(default="", max_length=64)


class MemoryRecallRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=200)
    limit: int = Field(default=6, ge=1, le=15)


@router.get("")
def list_memories(
    user: SessionUser,
    include_history: bool = Query(default=False),
):
    scope = _scope_for_user(user)
    with db() as c:
        if include_history:
            rows = c.execute(
                """SELECT id, owner, scope, tier, slot_key, content, confidence, access_count,
                          valid_from, valid_to, last_accessed
                   FROM agent_memory
                   WHERE owner=%s AND scope=%s
                   ORDER BY (valid_to IS NOT NULL), tier, last_accessed DESC LIMIT 60""",
                (user["owner"], scope),
            ).fetchall()
        else:
            rows = c.execute(
                """SELECT id, owner, scope, tier, slot_key, content, confidence, access_count,
                          valid_from, valid_to, last_accessed
                   FROM agent_memory
                   WHERE owner=%s AND scope=%s AND valid_to IS NULL
                   ORDER BY tier, last_accessed DESC LIMIT 40""",
                (user["owner"], scope),
            ).fetchall()
        counts = c.execute(
            """SELECT
                 COUNT(*) FILTER (WHERE valid_to IS NULL) AS active_count,
                 COUNT(*) FILTER (WHERE valid_to IS NULL AND tier='semantic') AS semantic_count,
                 COUNT(*) FILTER (WHERE valid_to IS NULL AND tier='episodic') AS episodic_count,
                 COUNT(*) FILTER (WHERE valid_to IS NULL AND tier='procedural') AS procedural_count,
                 COUNT(*) FILTER (WHERE valid_to IS NOT NULL) AS superseded_count
               FROM agent_memory WHERE owner=%s AND scope=%s""",
            (user["owner"], scope),
        ).fetchone()
    link_cnt = 0
    try:
        with db() as c2:
            link_cnt = int(
                c2.execute(
                    "SELECT COUNT(*) AS n FROM agent_memory_link WHERE owner=%s AND scope=%s",
                    (user["owner"], scope),
                ).fetchone()["n"]
                or 0
            )
    except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error):
        link_cnt = 0
    return {
        "scope": scope,
        "stats": {**{k: int(v or 0) for k, v in counts.items()}, "zettelkasten_links": link_cnt},
        "items": [_serialize(r) for r in rows],
    }


class MemoryForgetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    instruction: str = Field(min_length=2, max_length=200)


@router.post("", status_code=201)
def add_memory(body: MemoryCreate, user: SessionUser):
    scope = _scope_for_user(user)
    try:
        return upsert_memory(
            user["owner"],
            body.content,
            scope=scope,
            tier=body.tier,
            slot_key=body.slot_key,
            confidence=0.95,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/forget-natural")
def natural_forget_memory(body: MemoryForgetRequest, user: SessionUser):
    scope = _scope_for_user(user)
    targets = detect_forget_targets(body.instruction)
    if not targets:
        return {"ok": False, "forgotten": 0, "targets": [], "detail": "未识别到明确的遗忘维度（可指定预算/品牌/静音/自提/规则等）"}
    cnt = apply_natural_forget(user["owner"], targets, scope=scope)
    return {"ok": True, "forgotten": cnt, "targets": targets}


@router.post("/recall")
def test_recall(body: MemoryRecallRequest, user: SessionUser):
    scope = _scope_for_user(user)
    items = recall_memories(user["owner"], body.query, scope=scope, limit=body.limit, touch=False)
    return {"query": body.query, "scope": scope, "items": items}


@router.post("/consolidate")
def run_consolidate(user: SessionUser):
    scope = _scope_for_user(user)
    return consolidate_memories(user["owner"], scope=scope)


@router.delete("/{memory_id}")
def forget_memory(memory_id: UUID, user: SessionUser):
    scope = _scope_for_user(user)
    with db() as c:
        row = c.execute(
            "DELETE FROM agent_memory WHERE id=%s AND owner=%s AND scope=%s RETURNING id",
            (memory_id, user["owner"], scope),
        ).fetchone()
    if not row:
        raise HTTPException(404, "未找到该记忆条目")
    return {"ok": True, "deleted": str(memory_id)}
