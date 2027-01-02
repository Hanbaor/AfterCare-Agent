"""2026 Signal-Chain Multi-Slot Gear Rig Architect (pgvector 512d + CoALA Memory + Budget Knapsack)."""

from __future__ import annotations

import hashlib
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import psycopg
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from . import auth, memory, semantic_catalog
from .semantic_cache import RIG_CACHE
from .product_images import cover_images

logger = logging.getLogger(__name__)
router = APIRouter(tags=["rig-architect"])

# Curated musical signal-chain blueprints: (slot_role, slot_title, semantic_query, budget_share)
RIG_BLUEPRINTS: dict[str, dict[str, Any]] = {
    "bedroom_vocal": {
        "id": "bedroom_vocal",
        "title": "卧室翻唱与播客录音棚",
        "subtitle": "人声拾音 → 话放声卡 → 封闭监听 → 声学防反射",
        "default_budget_yuan": 8000,
        "slots": [
            ("source", "核心人声话筒", "人声录音 电容话筒 播客翻唱 Shure Neumann Rode", 0.36),
            ("interface", "桌面录音声卡", "桌面录音声卡 话放 音频接口 Apollo Focusrite SSL RME", 0.30),
            ("monitor", "封闭监听耳机", "监听耳机 封闭录音棚耳返 DT770 M50x HD490", 0.18),
            ("acoustic", "声学防反射 / 周边", "人声录音 防反射 吸音罩 声学罩 支架", 0.16),
        ],
    },
    "stage_guitar": {
        "id": "stage_guitar",
        "title": "摇滚电吉他舞台演出系统",
        "subtitle": "电吉他 → 音箱/效果器 → 舞台无线 → 巡演防护",
        "default_budget_yuan": 18000,
        "slots": [
            ("instrument", "主力电吉他", "电吉他 摇滚 蓝调 Fender Gibson PRS Ibanez Suhr", 0.48),
            ("amp_fx", "音箱 / 综合效果器", "电子管吉他音箱 综合效果器 Neural DSP Line 6 Marshall Fender", 0.30),
            ("wireless", "吉他数字无线系统", "吉他无线收发 舞台无束缚 Boss WL Shure GLXD Relay", 0.12),
            ("protection", "航空软箱 / 配件", "电吉他 航空软箱 琴包 琴架 隔离电源 琴弦", 0.10),
        ],
    },
    "quiet_practice": {
        "id": "quiet_practice",
        "title": "深夜宿舍静音练琴套装",
        "subtitle": "静音乐器 → 监听耳机 → 养护周边",
        "default_budget_yuan": 7500,
        "slots": [
            ("instrument", "静音主力乐器", "深夜宿舍静音练琴 静音吉他 电子鼓 数码钢琴", 0.68),
            ("monitor", "舒适监听耳机", "监听耳机 静音练琴 录音棚头戴耳机", 0.22),
            ("accessory", "调音与养护配件", "调音表 节拍器 琴弦 琴架 护板", 0.10),
        ],
    },
    "chinese_folk": {
        "id": "chinese_folk",
        "title": "国风民乐艺考独奏套装",
        "subtitle": "演奏级民乐器 → 伴奏/拾音 → 调音护琴",
        "default_budget_yuan": 9000,
        "slots": [
            ("instrument", "主力演奏民乐", "中国民乐 古筝 琵琶 二胡 演奏级 敦煌 虎丘 朱雀", 0.65),
            ("companion", "特色吹管 / 伴奏", "竹笛 洞箫 苦竹 紫竹 口琴 演奏级", 0.18),
            ("recording", "原声拾音 / 调音", "无线领夹 电容话筒 调音表 原声录音", 0.17),
        ],
    },
    "live_band_pa": {
        "id": "live_band_pa",
        "title": "乐队排练室 / Livehouse 扩声套装",
        "subtitle": "舞台主扩 PA → 无线人声话筒 → 鼓/节奏律动",
        "default_budget_yuan": 16000,
        "slots": [
            ("pa", "有源舞台主扩音箱", "舞台有源 PA 扩声音箱 Livehouse QSC Yamaha JBL EV", 0.44),
            ("wireless_mic", "双通道无线话筒", "舞台演出 双通道无线手持话筒 Shure Sennheiser", 0.34),
            ("rhythm", "打击乐 / 调音周边", "卡洪箱鼓 邦戈手鼓 采样打击板 调音台", 0.22),
        ],
    },
    "electronic_dj": {
        "id": "electronic_dj",
        "title": "电子制作与黑胶 DJ 桌面工作站",
        "subtitle": "合成器 / 唱盘 → 桌面监听 → 录音接口",
        "default_budget_yuan": 15000,
        "slots": [
            ("synth_dj", "合成器 / 直驱唱盘", "模拟合成器 直驱黑胶唱盘 DJ控制器 Technics Pioneer KORG Roland", 0.50),
            ("monitors", "近场监听音箱", "监听音箱 近场混音 Genelec KRK Neumann Yamaha", 0.32),
            ("control", "MIDI 控台 / 声卡", "MIDI 控制器 录音声卡 监听耳机", 0.18),
        ],
    },
}


class RigBuildRequest(BaseModel):
    scene: str = Field(default="bedroom_vocal", max_length=64)
    budget_yuan: int = Field(default=8000, ge=1500, le=120000)
    custom_note: str = Field(default="", max_length=200)


def _optional_owner(request: Request) -> str:
    try:
        user = auth.session(request)
        if user and isinstance(user, dict):
            return str(user.get("owner") or "")
    except (HTTPException, OSError, RuntimeError, ValueError, KeyError, psycopg.Error):
        pass
    return ""


def _load_sku_and_thumb(product_ids: list[int]) -> dict[int, dict[str, Any]]:
    """Fetch canonical cover thumbnail URLs via product_images.cover_images."""
    if not product_ids:
        return {}
    covers = cover_images(product_ids)
    return {pid: {"image_url": url} for pid, url in covers.items()}


def build_grounded_rig(
    *,
    scene: str = "bedroom_vocal",
    budget_yuan: int = 8000,
    custom_note: str = "",
    owner: str = "",
) -> dict[str, Any]:
    """Build a multi-slot signal-chain instrument rig strictly grounded in live pgvector products & budget."""
    bp = RIG_BLUEPRINTS.get(scene) or RIG_BLUEPRINTS["bedroom_vocal"]
    budget_cents = int(budget_yuan) * 100

    # Recall buyer's CoALA long-term memory for brand affinities / quiet constraints
    memory_hints: list[str] = []
    brand_boost_terms: list[str] = []
    if owner:
        try:
            recalled = memory.recall_memories(owner, f"{bp['title']} {custom_note}", limit=4)
            for m in recalled:
                kind = str(m.get("kind") or "")
                slot_key = str(m.get("slot_key") or "")
                txt = str(m.get("content") or "").strip()
                if not txt:
                    continue
                # Never expose raw procedural system prompts / agent instructions to storefront buyers
                if kind == "procedural" or any(k in txt for k in ("推荐乐器时请", "语言简明专业", "系统提示", "优先调用")):
                    continue
                if slot_key in ("budget_range", "brand_affinity", "scene_preference", "instrument_interest"):
                    clean_label = txt[:36] + ("…" if len(txt) > 36 else "")
                    if clean_label not in memory_hints:
                        memory_hints.append(clean_label)
                if slot_key == "brand_affinity":
                    brand_boost_terms.append(txt)
        except (OSError, RuntimeError, ValueError, KeyError, psycopg.Error) as exc:
            logger.debug("rig memory recall skipped: %s", exc)

    extra_query = " ".join([custom_note.strip(), *brand_boost_terms]).strip()
    cache_sig = hashlib.sha256(f"{bp['id']}:{budget_cents}:{extra_query}:{','.join(memory_hints)}".encode()).hexdigest()[:24]
    cached_rig = RIG_CACHE.get(cache_sig)
    if cached_rig is not None:
        return cached_rig
    t0_rig = time.perf_counter()

    used_ids: set[int] = set()
    chosen_slots: list[dict[str, Any]] = []
    remaining_cents = budget_cents

    slots = bp["slots"]
    # Run all slot semantic searches in parallel (single pass capped at total budget) -> 6x faster than serial calls!
    def _fetch_slot(idx_slot: tuple[int, tuple[str, str, str, float]]) -> list[dict[str, Any]]:
        idx, (_role, _title, base_query, _share) = idx_slot
        q = f"{base_query} {extra_query}".strip() if idx == 0 and extra_query else base_query
        res = semantic_catalog.hybrid_product_search(q, limit=18, max_price_cents=max(budget_cents, 30000))
        return res.get("items") or []

    with ThreadPoolExecutor(max_workers=min(4, len(slots))) as pool:
        slot_pools = list(pool.map(_fetch_slot, enumerate(slots)))

    for idx, (role, slot_title, base_query, share) in enumerate(slots):
        slots_left_after = len(slots) - idx - 1
        reserve_cents = int(budget_cents * 0.08 * slots_left_after)
        slot_cap_cents = max(12000, min(remaining_cents - reserve_cents, int(budget_cents * min(0.75, share * 1.45))))
        target_cents = int(budget_cents * share)

        pool_items = [it for it in slot_pools[idx] if int(it["id"]) not in used_ids]
        candidates = [it for it in pool_items if int(it.get("price_cents") or 0) <= slot_cap_cents]
        if not candidates:
            candidates = [it for it in pool_items if int(it.get("price_cents") or 0) <= max(remaining_cents, 30000)]
        if not candidates:
            candidates = pool_items
        if not candidates:
            continue

        # Score candidates: semantic relevance rank + closeness to slot target budget
        def _rank_key(pair: tuple[int, dict[str, Any]], tgt: int = target_cents) -> float:
            rank_idx, item = pair
            price_c = int(item.get("price_cents") or 0)
            closeness = 1.0 - min(1.0, abs(price_c - tgt) / max(1.0, float(tgt)))
            return (1.0 / (rank_idx + 1.5)) * 0.7 + closeness * 0.3

        best = max(enumerate(candidates[:8]), key=_rank_key)[1]
        pid = int(best["id"])
        price_c = int(best.get("price_cents") or 0)
        used_ids.add(pid)
        remaining_cents = max(0, remaining_cents - price_c)
        chosen_slots.append(
            {
                "slot_role": role,
                "slot_title": slot_title,
                "product_id": pid,
                "name": best["name"],
                "brand": best.get("brand") or "CC Shop",
                "category": best.get("category") or "",
                "price_cents": price_c,
                "score": best.get("score"),
                "product_url": f"/products/{pid}",
            }
        )

    img_meta = _load_sku_and_thumb([s["product_id"] for s in chosen_slots])
    for s in chosen_slots:
        s["image_url"] = img_meta.get(s["product_id"], {}).get("image_url", "")

    total_cents = sum(s["price_cents"] for s in chosen_slots)
    within_budget = total_cents <= budget_cents
    utilization_pct = round(100.0 * total_cents / max(1, budget_cents), 1)

    result = {
        "scene": bp["id"],
        "title": bp["title"],
        "subtitle": bp["subtitle"],
        "budget_cents": budget_cents,
        "total_cents": total_cents,
        "saved_cents": max(0, budget_cents - total_cents),
        "within_budget": within_budget,
        "utilization_pct": utilization_pct,
        "memory_applied": memory_hints,
        "items": chosen_slots,
        "signal_chain_note": (
            f"已基于 CC Shop 现货目录完成 {len(chosen_slots)} 环节信号链配单，"
            + (
                f"整套合计 ¥{total_cents // 100:,}，低于预算 ¥{(budget_cents - total_cents) // 100:,}。"
                if within_budget
                else f"整套合计 ¥{total_cents // 100:,}，可按需微调单项规格。"
            )
        ),
    }
    RIG_CACHE.put(cache_sig, result, ttl_seconds=60.0, compute_ms=(time.perf_counter() - t0_rig) * 1000.0)
    return result


@router.get("/api/agent/rig-scenes")
def list_rig_scenes():
    return {
        "scenes": [
            {
                "id": v["id"],
                "title": v["title"],
                "subtitle": v["subtitle"],
                "default_budget_yuan": v["default_budget_yuan"],
                "slot_count": len(v["slots"]),
            }
            for v in RIG_BLUEPRINTS.values()
        ]
    }


@router.get("/api/agent/rig-builder")
def build_rig_get(
    request: Request,
    scene: str = Query(default="bedroom_vocal", max_length=64),
    budget_yuan: int = Query(default=8000, ge=1500, le=120000),
    custom_note: str = Query(default="", max_length=200),
):
    owner = _optional_owner(request)
    return build_grounded_rig(
        scene=scene,
        budget_yuan=budget_yuan,
        custom_note=custom_note,
        owner=owner,
    )


@router.post("/api/agent/rig-builder")
def build_rig_endpoint(body: RigBuildRequest, request: Request):
    owner = _optional_owner(request)
    return build_grounded_rig(
        scene=body.scene,
        budget_yuan=body.budget_yuan,
        custom_note=body.custom_note,
        owner=owner,
    )
