"""Multimodal Vision-Language After-Sales Inspection powered by Qwen3-VL via worker."""

import base64
import io
import json
import logging
import os
import re
import time
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile

from . import auth, gear_kg, policy, semantic_catalog, service_cases
from .config import required
from .db import db
from .image_uploads import read_image
from .merchant_agent import _chat_complete
from .merchants import merchant_backend
from .product_images import cover_images
from .rate_limit import enforce_rate_limit
from .time_format import utc_text

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/vision")
SessionUser = Annotated[dict, Depends(auth.session)]

DEFAULT_VISION_MODEL = "Qwen/Qwen3-VL-8B-Instruct"

VALID_MATCH = {"MATCH", "PARTIAL", "MISMATCH", "UNCLEAR"}
VALID_SEVERITY = {"NONE", "MINOR", "MODERATE", "SEVERE"}
VALID_ACTION = {"APPROVE_RETURN", "OFFER_PARTIAL_FIX", "NEED_MORE_PHOTOS", "MANUAL_REVIEW"}


def _extract_json(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    m = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not m:
        raise ValueError("vision model did not return JSON")
    return json.loads(m.group(0))


def _shrink_image(raw_bytes: bytes, mime: str) -> tuple[str, str]:
    """Resize large photos to <=1024px JPEG/WebP for fast multimodal inference."""
    try:
        from PIL import Image

        im = Image.open(io.BytesIO(raw_bytes))
        if max(im.size) > 1024:
            im.thumbnail((1024, 1024))
        buf = io.BytesIO()
        im.convert("RGB").save(buf, format="JPEG", quality=82)
        return base64.b64encode(buf.getvalue()).decode("ascii"), "image/jpeg"
    except (OSError, ValueError):
        return base64.b64encode(raw_bytes).decode("ascii"), mime or "image/jpeg"


def _normalize_report(raw: dict) -> dict:
    item_match = str(raw.get("item_match") or "UNCLEAR").upper()
    if item_match not in VALID_MATCH:
        item_match = "UNCLEAR"
    severity = str(raw.get("severity") or "NONE").upper()
    if severity not in VALID_SEVERITY:
        severity = "NONE"
    action = str(raw.get("recommended_action") or "MANUAL_REVIEW").upper()
    if action not in VALID_ACTION:
        action = "MANUAL_REVIEW"
    findings = raw.get("findings")
    if not isinstance(findings, list):
        findings = [str(findings)] if findings else []
    findings = [str(f).strip()[:160] for f in findings if str(f).strip()][:6]
    try:
        conf = max(0.0, min(1.0, float(raw.get("confidence", 0.78))))
    except (TypeError, ValueError):
        conf = 0.78
    return {
        "item_match": item_match,
        "damage_detected": bool(raw.get("damage_detected", severity != "NONE")),
        "severity": severity,
        "findings": findings or ["已完成外观与乐器细节扫描"],
        "policy_assessment": str(raw.get("policy_assessment") or "建议结合 P02-1 乐器退换条款由商家核验。")[:360],
        "recommended_action": action,
        "confidence": round(conf, 2),
    }


async def run_vision_inspection(payload: dict) -> dict:
    """Executed inside `worker` (which owns LLM_API_KEY)."""
    image_b64 = payload.get("image_b64") or ""
    mime = payload.get("mime") or "image/jpeg"
    product_name = (payload.get("product_name") or "乐器商品").strip()
    issue_note = (payload.get("issue_note") or "").strip()
    attachment_id = payload.get("attachment_id")

    if not image_b64 and attachment_id:
        with db() as conn:
            row = conn.execute(
                "SELECT content, mime FROM ticket_media WHERE id=%s", (attachment_id,)
            ).fetchone()
        if not row:
            raise ValueError("未找到该图片附件")
        image_b64, mime = _shrink_image(bytes(row["content"]), row["mime"] or "image/jpeg")

    if not image_b64:
        raise ValueError("缺少待检测图片数据")

    clauses = policy.search("mall", "退货 破损 划痕 序列号 包装 配件")[:2]
    policy_ctx = "\n".join(f"[{c['clause']}] {c['title']}: {c['body']}" for c in clauses)

    vision_model = os.getenv("VISION_MODEL") or DEFAULT_VISION_MODEL
    data_uri = f"data:{mime};base64,{image_b64}"

    system_prompt = (
        "你是 CC Shop 专业器乐售后视觉质检 AI。你只做客观的图像事实核验，不编造图中不存在的损伤。\n"
        "请严格只输出一个合法 JSON 对象，包含以下字段：\n"
        '- "item_match": "MATCH" | "PARTIAL" | "MISMATCH" | "UNCLEAR"（图片主体与声称商品是否一致）\n'
        '- "damage_detected": true | false（是否观察到划痕、磕碰、裂纹、零件缺失或包装破损）\n'
        '- "severity": "NONE" | "MINOR" | "MODERATE" | "SEVERE"\n'
        '- "findings": string[]（2-4 条简洁中文视觉观察，如琴体外观、木材/面板、配件或包装状态）\n'
        '- "policy_assessment": string（结合下方条款给出 1-2 句售后资格预审结论）\n'
        '- "recommended_action": "APPROVE_RETURN" | "OFFER_PARTIAL_FIX" | "NEED_MORE_PHOTOS" | "MANUAL_REVIEW"\n'
        '- "confidence": 0.0-1.0\n\n'
        f"参考售后政策：\n{policy_ctx}"
    )

    user_content = [
        {"type": "image_url", "image_url": {"url": data_uri}},
        {
            "type": "text",
            "text": f"声称商品：{product_name}\n问题描述：{issue_note or '请检测乐器外观完好度、是否存在运输/使用损伤及配件状态。'}",
        },
    ]

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]

    content, used_model = await _chat_complete(
        messages,
        task="vision-inspect",
        model_override=vision_model,
        is_vision=True,
        temperature=0.15,
        max_tokens=500,
    )
    try:
        parsed = _normalize_report(_extract_json(content))
    except (ValueError, json.JSONDecodeError, KeyError, TypeError):
        parsed = _normalize_report(
            {
                "item_match": "UNCLEAR",
                "damage_detected": False,
                "severity": "NONE",
                "findings": [content[:140] or "视觉初检完成，建议补充清晰特写照片复核"],
                "policy_assessment": "已记录视觉初检意见，建议人工复核细节。",
                "recommended_action": "MANUAL_REVIEW",
                "confidence": 0.65,
            }
        )
    return {**parsed, "model": used_model}


def _row_to_dict(row) -> dict:
    return {
        "id": str(row["id"]),
        "ticket_id": str(row["ticket_id"]) if row["ticket_id"] else None,
        "attachment_id": str(row["attachment_id"]) if row["attachment_id"] else None,
        "product_name": row["product_name"],
        "model": row["model"],
        "item_match": row["item_match"],
        "damage_detected": bool(row["damage_detected"]),
        "severity": row["severity"],
        "findings": row["findings"] or [],
        "policy_assessment": row["policy_assessment"],
        "recommended_action": row["recommended_action"],
        "confidence": float(row["confidence"] or 0),
        "created_at": utc_text(row["created"]),
    }


def _assert_ticket_access(conn, ticket_id: UUID, user: dict) -> dict:
    row = service_cases.detail(conn, ticket_id)
    if user["role"] == "operator":
        return row
    if user["role"] == "customer":
        if row["owner"] != user["owner"]:
            raise HTTPException(404, "未找到该服务记录")
        return row
    if user["role"] == "merchant":
        scope_data = merchant_backend(user["owner"], "scope_ids", {})
        allowed_items = set(scope_data.get("order_items") or [])
        if row.get("item") and str(row["item"]) in allowed_items:
            return row
        a2a_id = (row.get("facts") or {}).get("a2a_id")
        if a2a_id:
            owned_a2a = conn.execute(
                """SELECT 1 FROM a2a_negotiation n
                   JOIN merchant_store s ON s.id=n.store_id
                   WHERE n.id=%s AND s.owner=%s AND s.status='APPROVED'""",
                (a2a_id, user["owner"]),
            ).fetchone()
            if owned_a2a:
                return row
    raise HTTPException(403, "无权查看该服务单验损报告")


async def _call_worker_vision(payload: dict) -> dict:
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=60) as client:
            resp = await client.post(
                "http://127.0.0.1:18782/internal/vision-inspect",
                headers={"X-Internal-Secret": required("TOOL_TOKEN_SECRET")},
                json=payload,
            )
    except httpx.HTTPError as exc:
        raise HTTPException(503, "视觉验损服务暂时不可用") from exc
    if resp.status_code != 200:
        detail = None
        try:
            detail = resp.json().get("detail")
        except (ValueError, AttributeError):
            detail = None
        raise HTTPException(resp.status_code, detail or "视觉验损暂时不可用，请稍后重试")
    return resp.json()


@router.get("/tickets/{ticket_id}/inspections")
def list_ticket_inspections(ticket_id: UUID, user: SessionUser):
    with db() as conn:
        _assert_ticket_access(conn, ticket_id, user)
        rows = conn.execute(
            "SELECT * FROM vision_inspection WHERE ticket_id=%s ORDER BY created DESC",
            (ticket_id,),
        ).fetchall()
    return {"items": [_row_to_dict(r) for r in rows]}


@router.post("/tickets/{ticket_id}/attachments/{attachment_id}/inspect")
async def inspect_ticket_attachment(
    ticket_id: UUID,
    attachment_id: UUID,
    request: Request,
    user: SessionUser,
    force: bool = False,
):
    enforce_rate_limit(request, "vision_inspect", 12)
    with db() as conn:
        trow = _assert_ticket_access(conn, ticket_id, user)
        att = conn.execute(
            "SELECT id, name FROM ticket_media WHERE id=%s AND ticket=%s",
            (attachment_id, ticket_id),
        ).fetchone()
        if not att:
            raise HTTPException(404, "未找到该图片附件")
        if not force:
            cached = conn.execute(
                "SELECT * FROM vision_inspection WHERE attachment_id=%s",
                (attachment_id,),
            ).fetchone()
            if cached:
                return _row_to_dict(cached)
        prod = (trow.get("facts") or {}).get("product") or {}
        product_name = prod.get("title") or trow.get("subject") or "乐器商品"
        issue_note = trow.get("subject") or ""
        owner = trow["owner"]

    report = await _call_worker_vision(
        {
            "attachment_id": str(attachment_id),
            "product_name": product_name,
            "issue_note": issue_note,
        }
    )
    with db() as conn:
        saved = conn.execute(
            """INSERT INTO vision_inspection(
                   ticket_id, attachment_id, owner, product_name, model,
                   item_match, damage_detected, severity, findings,
                   policy_assessment, recommended_action, confidence
               ) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s)
               ON CONFLICT (attachment_id) WHERE attachment_id IS NOT NULL
               DO UPDATE SET model=EXCLUDED.model, item_match=EXCLUDED.item_match,
                   damage_detected=EXCLUDED.damage_detected, severity=EXCLUDED.severity,
                   findings=EXCLUDED.findings, policy_assessment=EXCLUDED.policy_assessment,
                   recommended_action=EXCLUDED.recommended_action, confidence=EXCLUDED.confidence,
                   created=now()
               RETURNING *""",
            (
                ticket_id,
                attachment_id,
                owner,
                product_name[:120],
                report["model"],
                report["item_match"],
                report["damage_detected"],
                report["severity"],
                json.dumps(report["findings"], ensure_ascii=False),
                report["policy_assessment"],
                report["recommended_action"],
                report["confidence"],
            ),
        ).fetchone()
    return _row_to_dict(saved)


@router.post("/quick-inspect")
async def quick_inspect_photo(
    request: Request,
    user: SessionUser,
    product_name: str = "乐器商品",
    issue: str = "",
):
    """Instant multimodal photo damage pre-check before submitting a return or ticket."""
    if user["role"] not in ("customer", "merchant", "operator"):
        raise HTTPException(403, "请先登录")
    enforce_rate_limit(request, "vision_quick", 10)
    body, mime, _size = await read_image(request)
    b64, out_mime = _shrink_image(body, mime)
    report = await _call_worker_vision(
        {
            "image_b64": b64,
            "mime": out_mime,
            "product_name": product_name[:120],
            "issue_note": issue[:240],
        }
    )
    with db() as conn:
        saved = conn.execute(
            """INSERT INTO vision_inspection(
                   owner, product_name, model, item_match, damage_detected, severity,
                   findings, policy_assessment, recommended_action, confidence
               ) VALUES(%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s)
               RETURNING *""",
            (
                user["owner"],
                product_name[:120],
                report["model"],
                report["item_match"],
                report["damage_detected"],
                report["severity"],
                json.dumps(report["findings"], ensure_ascii=False),
                report["policy_assessment"],
                report["recommended_action"],
                report["confidence"],
            ),
        ).fetchone()
    return _row_to_dict(saved)


VALID_VISUAL_CATEGORIES = {
    "吉他与贝斯",
    "键盘与合成器",
    "音频与效果器",
    "管弦与打击乐",
    "声乐与监听",
    "乐器配件与周边",
}


def _normalize_visual_search(raw: dict) -> dict:
    inst_type = str(raw.get("instrument_type") or "乐器设备").strip()[:40]
    brand = str(raw.get("brand_guess") or "").strip()[:32]
    cat = str(raw.get("category") or "").strip()
    if cat not in VALID_VISUAL_CATEGORIES:
        cat = ""
    traits = raw.get("visual_traits")
    if not isinstance(traits, list):
        traits = [str(traits)] if traits else []
    clean_traits = [str(t).strip()[:28] for t in traits if str(t).strip()][:4]
    query = str(raw.get("search_query") or "").strip()[:100]
    if not query:
        query = " ".join(p for p in [brand, inst_type, *clean_traits[:2]] if p).strip() or inst_type
    try:
        conf = max(0.0, min(1.0, float(raw.get("confidence", 0.82))))
    except (TypeError, ValueError):
        conf = 0.82
    return {
        "instrument_type": inst_type,
        "brand_guess": brand,
        "category": cat,
        "visual_traits": clean_traits or ["实拍外观特征识别"],
        "search_query": query,
        "confidence": round(conf, 2),
    }


async def run_visual_instrument_search(payload: dict) -> dict:
    """Executed inside `worker` (which owns LLM_API_KEY) for Multimodal Visual Search."""
    image_b64 = payload.get("image_b64") or ""
    mime = payload.get("mime") or "image/jpeg"
    if not image_b64:
        raise ValueError("缺少待识别图片数据")

    vision_model = os.getenv("VISION_MODEL") or DEFAULT_VISION_MODEL
    data_uri = f"data:{mime};base64,{image_b64}"
    system_prompt = '你是 CC Shop 专业乐器与音频设备视觉识别专家。请观察图片中的乐器或录音设备，严格只输出一个合法 JSON 对象：\n- "instrument_type": string（精准中文乐器品类，如"电吉他"、"民谣吉他"、"大振膜电容话筒"、"古筝"、"模拟合成器"、"监听耳机"、"电子鼓"等）\n- "brand_guess": string（若外观特征明显可推测品牌如 Fender/Gibson/Neumann/Yamaha/Roland，否则留空 ""）\n- "category": "吉他与贝斯" | "键盘与合成器" | "音频与效果器" | "管弦与打击乐" | "声乐与监听" | "乐器配件与周边"\n- "visual_traits": string[]（2-4个简洁视觉特征，如琴体漆面、拾音器、琴头/振膜结构、配色）\n- "search_query": string（最适合中文乐器商城检索的关键词组合，不超过40字）\n- "confidence": 0.0-1.0'
    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": data_uri}},
                {"type": "text", "text": "请识别图中的乐器或专业音频设备，并给出商城同款检索词。"},
            ],
        },
    ]
    content, used_model = await _chat_complete(
        messages,
        task="vision-search",
        model_override=vision_model,
        is_vision=True,
        temperature=0.1,
        max_tokens=360,
    )
    try:
        parsed = _normalize_visual_search(_extract_json(content))
    except (ValueError, json.JSONDecodeError, KeyError, TypeError):
        parsed = _normalize_visual_search({"instrument_type": "专业乐器", "search_query": content[:40] or "吉他 合成器 话筒"})
    return {**parsed, "model": used_model}


@router.post("/visual-search")
async def visual_instrument_search(
    request: Request,
    file: Annotated[UploadFile, File(...)],
):
    """2026 Multimodal Visual Search: Qwen3-VL image understanding -> pgvector + HippoRAG 2 retrieval."""
    t0 = time.perf_counter()
    enforce_rate_limit(request, "vision_visual_search", 10)
    raw = await file.read()
    if not raw or len(raw) > 5 * 1024 * 1024:
        raise HTTPException(400, "请上传 5 MB 以内的有效乐器图片（JPG/PNG/WebP）")
    try:
        from PIL import Image

        with Image.open(io.BytesIO(raw)) as im:
            im.verify()
    except (OSError, ValueError) as exc:
        raise HTTPException(400, "图片格式无效，请上传 JPG/PNG/WebP 图片") from exc

    image_b64, mime = _shrink_image(raw, file.content_type or "image/jpeg")
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=60) as client:
            resp = await client.post(
                "http://127.0.0.1:18782/internal/vision-search",
                headers={"X-Internal-Secret": required("TOOL_TOKEN_SECRET")},
                json={"image_b64": image_b64, "mime": mime},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(503, "视觉识琴服务暂时不可用，请稍后重试") from exc
    if resp.status_code != 200:
        detail = None
        try:
            detail = resp.json().get("detail")
        except (ValueError, AttributeError):
            detail = None
        raise HTTPException(resp.status_code, detail or "拍照识琴暂时不可用，请稍后重试")

    rec = resp.json()
    search_q = str(rec.get("search_query") or rec.get("instrument_type") or "乐器").strip()
    sem = semantic_catalog.hybrid_product_search(search_q, limit=6)
    items = sem.get("items") or []
    pids = [int(it["id"]) for it in items]
    covers = cover_images(pids) if pids else {}
    matches = [
        {
            "id": int(it["id"]),
            "name": it["name"],
            "brand": it.get("brand") or "CC Shop",
            "category": it.get("category") or "",
            "price_cents": int(it.get("price_cents") or 0),
            "image_url": it.get("image_url") or covers.get(int(it["id"]), ""),
            "product_url": f"/products/{it['id']}",
            "semantic_score": float(it.get("semantic_score") or 0.0),
        }
        for it in items
    ]
    companions = []
    if matches:
        try:
            kg = gear_kg.get_product_kg_recommendations(matches[0]["id"], companion_limit=3)
            companions = kg.get("companions") or []
        except (OSError, RuntimeError, ValueError, KeyError):
            companions = []

    return {
        "recognition": rec,
        "matches": matches,
        "companions": companions,
        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
    }
