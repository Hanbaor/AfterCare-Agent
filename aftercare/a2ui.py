"""2026 A2UI (Agent-to-User Interface) Declarative Widget & MCP Elicitation Synthesizer."""

from __future__ import annotations

import re
from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, HTTPException, Query, Request

from . import auth, critic, gear_kg, rig_architect, semantic_catalog

router = APIRouter(tags=["a2ui"])

_RIG_RE = re.compile(r"(搭一套|配一套|整套|套装|全套|信号链|设备清单|录音棚套装|舞台系统)")
_BROAD_SHOP_RE = re.compile(r"(想买|推荐|选一把|挑一把|选一台|怎么选|入门|求推荐)")
_SPECIFIC_SCENE_RE = re.compile(r"(宿舍|静音|卧室|录音|翻唱|播客|舞台|演出|Livehouse|艺考|独奏|DJ|黑胶|乐队)")


def _optional_owner(request: Request) -> str:
    try:
        user = auth.session(request)
        if user and isinstance(user, dict):
            return str(user.get("owner") or "")
    except (HTTPException, OSError, RuntimeError, ValueError, KeyError, psycopg.Error):
        pass
    return ""


def _infer_rig_scene(text: str) -> str:
    s = text or ""
    if any(k in s for k in ("卧室", "翻唱", "录音", "播客", "话筒", "声卡")):
        return "bedroom_vocal"
    if any(k in s for k in ("电吉他", "摇滚", "音箱", "效果器")):
        return "stage_guitar"
    if any(k in s for k in ("静音", "宿舍", "深夜", "不扰民", "公寓")):
        return "quiet_practice"
    if any(k in s for k in ("古筝", "古琴", "琵琶", "二胡", "笛子", "民乐", "国风")):
        return "chinese_folk"
    if any(k in s for k in ("扩声", "PA", "无线话筒", "排练室", "Livehouse", "乐队")):
        return "live_band_pa"
    if any(k in s for k in ("DJ", "黑胶", "唱盘", "合成器", "电子音乐")):
        return "electronic_dj"
    return "bedroom_vocal"


def synthesize_a2ui_widget(query: str, *, owner: str = "") -> dict[str, Any]:
    """Synthesize a declarative A2UI v1 widget (Rig Bundle, MCP Elicitation, or HippoRAG 2 KG) for a buyer chat turn."""
    q = (query or "").strip()
    if not q or len(q) < 2:
        return {"a2ui_version": "1.0", "widget": None}

    # Skip after-sales/order-lookup queries so A2UI shopping widgets never clutter return workflows
    if any(k in q for k in ("退货", "退款", "订单", "物流", "快递", "工单", "政策", "条款", "怎么退")):
        return {"a2ui_version": "1.0", "widget": None}

    # Case 1: Multi-slot Signal-Chain Rig Builder widget right inside chat!
    if _RIG_RE.search(q):
        scene = _infer_rig_scene(q)
        budget = critic.extract_budget_ceiling_yuan(q) or rig_architect.RIG_BLUEPRINTS[scene]["default_budget_yuan"]
        budget = max(2500, min(100000, budget))
        rig = rig_architect.build_grounded_rig(scene=scene, budget_yuan=budget, custom_note=q[:80], owner=owner)
        return {
            "a2ui_version": "1.0",
            "widget": {
                "type": "a2ui.rig_bundle",
                "title": f"信号链配单 · {rig['title']}",
                "subtitle": rig["subtitle"],
                "budget_cents": rig["budget_cents"],
                "total_cents": rig["total_cents"],
                "within_budget": rig["within_budget"],
                "signal_chain_note": rig["signal_chain_note"],
                "memory_applied": rig["memory_applied"],
                "items": rig["items"],
            },
        }

    # Case 2: Ambiguous broad shopping request lacking budget OR scene -> MCP Elicitation Quick-Form!
    has_budget = critic.extract_budget_ceiling_yuan(q) is not None or bool(re.search(r"\d{3,5}", q))
    has_scene = bool(_SPECIFIC_SCENE_RE.search(q))
    if _BROAD_SHOP_RE.search(q) and (not has_budget or not has_scene):
        fields: list[dict[str, Any]] = []
        if not has_budget:
            fields.append(
                {
                    "id": "budget",
                    "label": "预算区间",
                    "options": ["3000以内", "3000-8000", "8000-20000", "20000以上旗舰"],
                }
            )
        if not has_scene:
            fields.append(
                {
                    "id": "scene",
                    "label": "主要使用场景",
                    "options": ["宿舍深夜静音练琴", "卧室翻唱与播客录音", "舞台乐队演出", "音乐学院艺考独奏"],
                }
            )
        return {
            "a2ui_version": "1.0",
            "widget": {
                "type": "a2ui.mcp_elicitation",
                "title": f"补充 {len(fields)} 项偏好，为你精准锁定最佳乐器",
                "protocol": "MCP Elicitation + A2UI v1.0",
                "base_query": q,
                "fields": fields,
            },
        }

    # Case 3: Specific instrument query -> Surface compact HippoRAG 2 compatibility companions for top hit!
    try:
        res = semantic_catalog.hybrid_product_search(q, limit=1)
        top = (res.get("items") or [None])[0]
        if top and float(top.get("semantic_score") or 0) >= 0.45:
            kg = gear_kg.get_product_kg_recommendations(int(top["id"]), companion_limit=3)
            if kg.get("companions"):
                return {
                    "a2ui_version": "1.0",
                    "widget": {
                        "type": "a2ui.kg_companions",
                        "title": f"HippoRAG 2 图谱推荐搭配 · {top['name'][:22]}",
                        "role_label": kg["role_label"],
                        "elapsed_ms": kg["elapsed_ms"],
                        "companions": kg["companions"],
                    },
                }
    except (HTTPException, OSError, RuntimeError, ValueError, KeyError, psycopg.Error):
        pass

    return {"a2ui_version": "1.0", "widget": None}


@router.get("/api/agent/a2ui-suggest")
def a2ui_suggest_endpoint(request: Request, q: Annotated[str, Query(min_length=1, max_length=200)]):
    owner = _optional_owner(request)
    return synthesize_a2ui_widget(q, owner=owner)
