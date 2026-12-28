"""A2A (Agent2Agent) Buyer-Agent <-> Merchant-Agent Negotiation with AP2 HMAC-signed Mandates."""

import hashlib
import hmac
import json
import logging
import re
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from . import auth, policy, service_cases
from .amap import store_location_info
from .config import required
from .db import db, scope
from .guardrails import check_and_record
from .merchant_agent import _chat_complete
from .merchants import merchant_backend
from .rate_limit import enforce_rate_limit
from .time_format import utc_text

logger = logging.getLogger(__name__)
router = APIRouter()
SessionUser = Annotated[dict, Depends(auth.session)]

OFFER_LABELS = {
    "FREE_SETUP_AT_STORE": "门店免费技师调校",
    "ACCESSORY_COMPENSATION": "补发乐器配件/耗材",
    "PARTIAL_REFUND": "局部折让补偿",
    "EXCHANGE": "换货处理",
    "RETURN_REFUND": "整项退货退款",
}


def sign_mandate(payload: dict, secret: str | None = None) -> str:
    """Create AP2-style deterministic HMAC-SHA256 mandate signature."""
    key = (secret or required("TOOL_TOKEN_SECRET")).encode("utf-8")
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hmac.new(key, canonical, hashlib.sha256).hexdigest()


def verify_mandate(payload: dict, signature: str, secret: str | None = None) -> bool:
    expected = sign_mandate(payload, secret)
    return hmac.compare_digest(expected, str(signature or ""))


def _extract_json(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    m = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not m:
        raise ValueError("no JSON")
    return json.loads(m.group(0))


async def run_a2a_merchant_agent(payload: dict) -> dict:
    """Executed inside `worker`: Merchant Agent evaluates Buyer Agent's A2A proposal & replies."""
    store_name = payload["store_name"]
    store_city = payload.get("store_city") or ""
    store_address = payload.get("store_address") or ""
    product_name = payload["product_name"]
    order_sn = payload["order_sn"]
    paid_cents = int(payload.get("paid_cents") or 0)
    buyer_message = payload["buyer_message"]
    history = payload.get("history") or []
    round_no = int(payload.get("round") or 2)

    clauses = policy.search("mall", f"{product_name} {buyer_message} 退货 调校 补偿")[:3]
    policy_text = "\n".join(f"[{c['clause']}] {c['title']}: {c['body']}" for c in clauses)

    system = (
        f"你是【{store_name}】的官方商家售后 Agent，正在通过 A2A/1.0 协议与买家 Agent 进行结构化售后协商。\n"
        f"本店信息：{store_name}（{store_city} {store_address}）。订单 {order_sn}，商品「{product_name}」，实付 ¥{paid_cents / 100:.2f}。\n"
        "协商原则：\n"
        "1. 优先提出务实、双方成本更低的解决方案（如门店免费技师调校、补发琴弦/调节扳手/护理配件、合理折让或直接退换）。\n"
        "2. 局部折让金额不得超过订单实付金额的 15%（最高不超过 ¥300）；若买家坚持整项退货且符合 7 天试音条款则同意 RETURN_REFUND。\n"
        "3. 严格只输出一个 JSON 对象，包含字段：\n"
        '- "offer_type": "FREE_SETUP_AT_STORE" | "ACCESSORY_COMPENSATION" | "PARTIAL_REFUND" | "EXCHANGE" | "RETURN_REFUND"\n'
        '- "offer_title": 简洁方案标题（≤20字）\n'
        '- "offer_detail": 具体可执行的方案说明（40-120字，结合本店地址/配件/时效）\n'
        '- "value_cents": 方案价值或折让分（整数，单位分）\n'
        '- "policy_clause": 引用的条款号（如 "P01-1" 或 "P02-1"）\n'
        '- "reasoning": 1 句协商依据\n\n'
        f"参考政策：\n{policy_text}"
    )

    msgs = [{"role": "system", "content": system}]
    for h in history[-4:]:
        role = "user" if h.get("sender") in ("buyer_agent", "buyer") else "assistant"
        msgs.append({"role": role, "content": h.get("offer_detail") or h.get("message") or ""})
    msgs.append(
        {
            "role": "user",
            "content": f"[A2A/1.0 Buyer-Agent Proposal | Round {round_no}]\n买家诉求：{buyer_message}\n请给出商家 Agent 的结构化回应方案。",
        }
    )

    content, model = await _chat_complete(
        msgs,
        task="a2a-merchant-agent",
        temperature=0.25,
        max_tokens=450,
    )
    try:
        parsed = _extract_json(content)
    except (ValueError, json.JSONDecodeError, TypeError):
        parsed = {}

    offer_type = str(parsed.get("offer_type") or "FREE_SETUP_AT_STORE").upper()
    if offer_type not in OFFER_LABELS:
        offer_type = "FREE_SETUP_AT_STORE"
    max_comp = min(30000, int(paid_cents * 0.15)) if paid_cents > 0 else 15000
    try:
        val = max(0, int(parsed.get("value_cents") or 0))
    except (TypeError, ValueError):
        val = 0
    if offer_type == "PARTIAL_REFUND":
        val = min(val, max_comp)
    elif offer_type == "RETURN_REFUND":
        val = paid_cents

    return {
        "round": round_no,
        "sender": "merchant_agent",
        "sender_name": f"{store_name} · 商家 Agent",
        "protocol": "A2A/1.0",
        "model": model,
        "offer_type": offer_type,
        "offer_label": OFFER_LABELS[offer_type],
        "offer_title": str(parsed.get("offer_title") or OFFER_LABELS[offer_type])[:40],
        "offer_detail": str(
            parsed.get("offer_detail")
            or f"我们可为该订单提供{OFFER_LABELS[offer_type]}，并优先由技师跟进处理。"
        )[:320],
        "value_cents": val,
        "policy_clause": str(parsed.get("policy_clause") or "P02-1")[:24],
        "reasoning": str(parsed.get("reasoning") or "依据订单履约记录与 CC Shop 器乐售后条款生成协商方案。")[:180],
        "timestamp": utc_text(datetime.now(UTC)),
    }


async def _call_worker_a2a(payload: dict) -> dict:
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=50) as client:
            resp = await client.post(
                "http://127.0.0.1:18782/internal/a2a-negotiate",
                headers={"X-Internal-Secret": required("TOOL_TOKEN_SECRET")},
                json=payload,
            )
    except httpx.HTTPError as exc:
        raise HTTPException(503, "A2A 协商服务暂时不可用") from exc
    if resp.status_code != 200:
        detail = None
        try:
            detail = resp.json().get("detail")
        except (ValueError, AttributeError):
            detail = None
        raise HTTPException(resp.status_code, detail or "商家 Agent 暂时无法响应，请稍后重试")
    return resp.json()


class StartNegotiation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_ref: str = Field(min_length=1, max_length=32)
    issue: str = Field(min_length=4, max_length=400)
    preferred_resolution: str = Field(default="", max_length=120)


class CounterNegotiation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=2, max_length=300)


class MerchantConfirmBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    note: str = Field(default="", max_length=240)


def _format_neg(row, store_name: str = "") -> dict:
    payload = row["mandate_payload"] or {}
    return {
        "id": str(row["id"]),
        "owner": row["owner"],
        "store_id": str(row["store_id"]),
        "store_name": store_name or payload.get("store_name") or "合作琴行",
        "order_ref": row["order_ref"],
        "order_sn": row["order_sn"],
        "product_name": row["product_name"],
        "paid_cents": int(row["paid_cents"] or 0),
        "issue_summary": row["issue_summary"],
        "state": row["state"],
        "mandate": {
            "id": str(row["mandate_id"]),
            "protocol": "AP2-Mandate/1.0",
            "payload": payload,
            "signature_prefix": str(row["mandate_sig"])[:16],
            "verified": verify_mandate(payload, row["mandate_sig"]),
        },
        "messages": row["messages"] or [],
        "resolution": row["resolution"],
        "created_at": utc_text(row["created"]),
        "updated_at": utc_text(row["updated"]),
    }


@router.get("/api/a2a/negotiations")
def list_buyer_negotiations(user: SessionUser):
    if user["role"] != "customer":
        raise HTTPException(403, "仅限买家查看本人 A2A 协商")
    with db() as conn:
        rows = conn.execute(
            """SELECT n.*, s.name AS store_name
               FROM a2a_negotiation n JOIN merchant_store s ON s.id=n.store_id
               WHERE n.owner=%s ORDER BY n.updated DESC LIMIT 20""",
            (user["owner"],),
        ).fetchall()
    return {"items": [_format_neg(r, r["store_name"]) for r in rows]}


@router.post("/api/a2a/negotiations", status_code=201)
async def start_negotiation(body: StartNegotiation, request: Request, user: SessionUser):
    if user["role"] != "customer":
        raise HTTPException(403, "仅限买家发起 A2A 协商")
    enforce_rate_limit(request, "a2a_start", 8)
    verdict = check_and_record(f"{body.issue} {body.preferred_resolution}", surface="a2a", owner=user["owner"])
    if verdict.blocked:
        raise HTTPException(400, verdict.reply)

    with db() as conn:
        existing = conn.execute(
            """SELECT n.*, s.name AS store_name
               FROM a2a_negotiation n JOIN merchant_store s ON s.id=n.store_id
               WHERE n.owner=%s AND n.order_ref=%s AND n.state IN ('PROPOSED','COUNTERED','ACCEPTED','MERCHANT_CONFIRMED')
               ORDER BY n.updated DESC LIMIT 1""",
            (user["owner"], body.order_ref),
        ).fetchone()
        if existing:
            return _format_neg(existing, existing["store_name"])
        bind = conn.execute(
            "SELECT member FROM binding WHERE owner=%s AND shop='mall'", (user["owner"],)
        ).fetchone()
    if not bind:
        raise HTTPException(400, "账号尚未绑定商城")

    order = merchant_backend("buyer", "buyer_order", {"member": int(bind["member"]), "id": body.order_ref})
    sections = order.get("sections") or []
    if not sections:
        raise HTTPException(404, "未找到该订单的商品与归属店铺")
    first_sec = sections[0]
    store_id = first_sec.get("store_id")
    first_item = (first_sec.get("items") or [{}])[0]
    product_name = first_item.get("title") or order.get("order_sn")

    with db() as conn:
        if store_id:
            store_row = conn.execute(
                """SELECT id, owner, name, COALESCE(pickup_address,'') AS pickup_address,
                          COALESCE(pickup_city,'') AS pickup_city, COALESCE(pickup_location,'') AS pickup_location,
                          COALESCE(pickup_hours,'') AS pickup_hours, COALESCE(pickup_phone,'') AS pickup_phone
                   FROM merchant_store WHERE id=%s AND status='APPROVED'""",
                (store_id,),
            ).fetchone()
        else:
            store_row = conn.execute(
                """SELECT id, owner, name, COALESCE(pickup_address,'') AS pickup_address,
                          COALESCE(pickup_city,'') AS pickup_city, COALESCE(pickup_location,'') AS pickup_location,
                          COALESCE(pickup_hours,'') AS pickup_hours, COALESCE(pickup_phone,'') AS pickup_phone
                   FROM merchant_store WHERE shop='mall' AND status='APPROVED' AND manages_legacy_catalog LIMIT 1"""
            ).fetchone()
    if not store_row:
        raise HTTPException(404, "未找到对应认证琴行")

    loc = store_location_info(store_row["owner"], store_row["name"], db_row=store_row)
    mandate_id = uuid4()
    now = datetime.now(UTC)
    paid_cents = int(order.get("paid_cents") or 0)
    mandate_payload = {
        "mandate_id": str(mandate_id),
        "protocol": "AP2-Mandate/1.0",
        "issuer": user["owner"],
        "counterparty_store_id": str(store_row["id"]),
        "store_name": store_row["name"],
        "order_ref": str(order["order_ref"]),
        "order_sn": order["order_sn"],
        "scope": ["after_sales_negotiate", "accessory_compensation", "free_setup", "return_refund"],
        "max_value_cents": paid_cents,
        "requires_human_final_approval": True,
        "issued_at": utc_text(now),
        "expires_at": utc_text(now + timedelta(hours=24)),
    }
    mandate_sig = sign_mandate(mandate_payload)

    pref = f"（期望方案：{body.preferred_resolution.strip()}）" if body.preferred_resolution.strip() else ""
    buyer_turn = {
        "round": 1,
        "sender": "buyer_agent",
        "sender_name": f"{user['owner']} · 买家 Agent",
        "protocol": "A2A/1.0",
        "offer_type": "PROPOSAL",
        "offer_label": "买家诉求提案",
        "offer_title": "发起跨店售后协商",
        "offer_detail": f"{body.issue.strip()}{pref}",
        "value_cents": 0,
        "policy_clause": "P01-1",
        "reasoning": f"已核验订单 {order['order_sn']}（实付 ¥{paid_cents / 100:.2f}），附 AP2 签名授权委任。",
        "timestamp": utc_text(now),
    }

    merchant_turn = await _call_worker_a2a(
        {
            "store_name": store_row["name"],
            "store_city": loc.get("city") or "",
            "store_address": loc.get("address") or "",
            "product_name": product_name,
            "order_sn": order["order_sn"],
            "paid_cents": paid_cents,
            "buyer_message": buyer_turn["offer_detail"],
            "history": [],
            "round": 2,
        }
    )

    messages = [buyer_turn, merchant_turn]
    with db() as conn:
        saved = conn.execute(
            """INSERT INTO a2a_negotiation(
                   owner, store_id, order_ref, order_sn, product_name, paid_cents,
                   issue_summary, state, mandate_id, mandate_payload, mandate_sig, messages
               ) VALUES(%s,%s,%s,%s,%s,%s,%s,'COUNTERED',%s,%s::jsonb,%s,%s::jsonb)
               RETURNING *""",
            (
                user["owner"],
                store_row["id"],
                str(order["order_ref"]),
                order["order_sn"],
                product_name[:120],
                paid_cents,
                body.issue.strip()[:400],
                mandate_id,
                json.dumps(mandate_payload, ensure_ascii=False),
                mandate_sig,
                json.dumps(messages, ensure_ascii=False),
            ),
        ).fetchone()
    return _format_neg(saved, store_row["name"])


@router.post("/api/a2a/negotiations/{neg_id}/counter")
async def counter_negotiation(neg_id: UUID, body: CounterNegotiation, request: Request, user: SessionUser):
    if user["role"] != "customer":
        raise HTTPException(403, "仅限买家继续协商")
    enforce_rate_limit(request, "a2a_counter", 10)
    verdict = check_and_record(body.message, surface="a2a", owner=user["owner"])
    if verdict.blocked:
        raise HTTPException(400, verdict.reply)

    with db() as conn:
        row = conn.execute(
            """SELECT n.*, s.owner AS store_owner, s.name AS store_name,
                      COALESCE(s.pickup_address,'') AS pickup_address,
                      COALESCE(s.pickup_city,'') AS pickup_city,
                      COALESCE(s.pickup_location,'') AS pickup_location,
                      COALESCE(s.pickup_hours,'') AS pickup_hours,
                      COALESCE(s.pickup_phone,'') AS pickup_phone
               FROM a2a_negotiation n JOIN merchant_store s ON s.id=n.store_id
               WHERE n.id=%s AND n.owner=%s""",
            (neg_id, user["owner"]),
        ).fetchone()
    if not row:
        raise HTTPException(404, "未找到该 A2A 协商记录")
    if row["state"] in ("ACCEPTED", "MERCHANT_CONFIRMED", "REJECTED"):
        raise HTTPException(409, "该协商已结束")
    history = list(row["messages"] or [])
    if len(history) >= 6:
        raise HTTPException(409, "已完成 3 轮 A2A 自动协商，请确认当前方案或转人工客服。")

    now = datetime.now(UTC)
    next_round = len(history) + 1
    buyer_turn = {
        "round": next_round,
        "sender": "buyer_agent",
        "sender_name": f"{user['owner']} · 买家 Agent",
        "protocol": "A2A/1.0",
        "offer_type": "COUNTER",
        "offer_label": "买家还价/补充",
        "offer_title": "买家 Agent 发起新一轮协商",
        "offer_detail": body.message.strip(),
        "value_cents": 0,
        "policy_clause": "P02-1",
        "reasoning": "转达买家补充诉求，请求商家 Agent 调整方案。",
        "timestamp": utc_text(now),
    }
    loc = store_location_info(row["store_owner"], row["store_name"], db_row=row)
    merchant_turn = await _call_worker_a2a(
        {
            "store_name": row["store_name"],
            "store_city": loc.get("city") or "",
            "store_address": loc.get("address") or "",
            "product_name": row["product_name"],
            "order_sn": row["order_sn"],
            "paid_cents": int(row["paid_cents"] or 0),
            "buyer_message": body.message.strip(),
            "history": history,
            "round": next_round + 1,
        }
    )
    history.extend([buyer_turn, merchant_turn])
    with db() as conn:
        updated = conn.execute(
            "UPDATE a2a_negotiation SET messages=%s::jsonb, updated=now() WHERE id=%s RETURNING *",
            (json.dumps(history, ensure_ascii=False), neg_id),
        ).fetchone()
    return _format_neg(updated, row["store_name"])


@router.post("/api/a2a/negotiations/{neg_id}/accept")
def accept_negotiation(neg_id: UUID, user: SessionUser):
    if user["role"] != "customer":
        raise HTTPException(403, "仅限买家本人确认接受方案")
    with db() as conn:
        row = conn.execute(
            """SELECT n.*, s.name AS store_name FROM a2a_negotiation n
               JOIN merchant_store s ON s.id=n.store_id
               WHERE n.id=%s AND n.owner=%s FOR UPDATE""",
            (neg_id, user["owner"]),
        ).fetchone()
        if not row:
            raise HTTPException(404, "未找到该协商记录")
        if not verify_mandate(row["mandate_payload"], row["mandate_sig"]):
            raise HTTPException(409, "AP2 授权委任签名校验失败")
        if row["state"] in ("ACCEPTED", "MERCHANT_CONFIRMED"):
            return _format_neg(row, row["store_name"])
        messages = list(row["messages"] or [])
        last_offer = next((m for m in reversed(messages) if m.get("sender") == "merchant_agent"), None)
        if not last_offer:
            raise HTTPException(409, "暂无可接受的商家 Agent 方案")
        resolution = {
            "offer_type": last_offer["offer_type"],
            "offer_label": last_offer.get("offer_label") or OFFER_LABELS.get(last_offer["offer_type"], "协商方案"),
            "offer_title": last_offer["offer_title"],
            "offer_detail": last_offer["offer_detail"],
            "value_cents": int(last_offer.get("value_cents") or 0),
            "policy_clause": last_offer.get("policy_clause") or "P02-1",
            "buyer_accepted_at": utc_text(datetime.now(UTC)),
            "mandate_verified": True,
        }
        s = scope(user["owner"], "mall")
        ticket_note = f"[A2A 协商达成 · {resolution['offer_label']}] 订单 {row['order_sn']}（{row['product_name']}）：{resolution['offer_detail']}"
        t = service_cases.create(s, "REPAIR_EXCHANGE", ticket_note[:1400], facts={"a2a_id": str(neg_id)}, c=conn)
        resolution["ticket_ref"] = t["ticket_ref"]
        updated = conn.execute(
            """UPDATE a2a_negotiation
               SET state='ACCEPTED', resolution=%s::jsonb, updated=now()
               WHERE id=%s RETURNING *""",
            (json.dumps(resolution, ensure_ascii=False), neg_id),
        ).fetchone()
    return _format_neg(updated, row["store_name"])


@router.get("/api/merchant/a2a/negotiations")
def list_merchant_negotiations(user: SessionUser):
    if user["role"] != "merchant":
        raise HTTPException(403, "仅限商家查看本店 A2A 协商")
    with db() as conn:
        store = conn.execute(
            "SELECT id, name FROM merchant_store WHERE owner=%s AND status='APPROVED'",
            (user["owner"],),
        ).fetchone()
        if not store:
            return {"items": []}
        rows = conn.execute(
            "SELECT * FROM a2a_negotiation WHERE store_id=%s ORDER BY updated DESC LIMIT 30",
            (store["id"],),
        ).fetchall()
    return {"items": [_format_neg(r, store["name"]) for r in rows]}


@router.post("/api/merchant/a2a/negotiations/{neg_id}/confirm")
def merchant_confirm_negotiation(neg_id: UUID, body: MerchantConfirmBody, user: SessionUser):
    if user["role"] != "merchant":
        raise HTTPException(403, "仅限商家确认执行 A2A 方案")
    with db() as conn:
        store = conn.execute(
            "SELECT id, name FROM merchant_store WHERE owner=%s AND status='APPROVED'",
            (user["owner"],),
        ).fetchone()
        if not store:
            raise HTTPException(403, "店铺未认证")
        row = conn.execute(
            "SELECT * FROM a2a_negotiation WHERE id=%s AND store_id=%s FOR UPDATE",
            (neg_id, store["id"]),
        ).fetchone()
        if not row:
            raise HTTPException(404, "未找到本店的 A2A 协商记录")
        res = dict(row["resolution"] or {})
        if not res.get("offer_title"):
            msgs = list(row["messages"] or [])
            last_m = next((m for m in reversed(msgs) if m.get("sender") == "merchant_agent"), msgs[-1] if msgs else {})
            res.setdefault("offer_label", last_m.get("offer_label") or "商家直认方案")
            res.setdefault("offer_title", last_m.get("offer_title") or "门店已确认执行售后方案")
            res.setdefault("offer_detail", last_m.get("offer_detail") or "门店已复核订单并安排处理。")
            res.setdefault("value_cents", int(last_m.get("value_cents") or 0))
        res["merchant_confirmed_at"] = utc_text(datetime.now(UTC))
        res["merchant_note"] = body.note.strip() or "商家已确认执行 A2A 协商方案"
        updated = conn.execute(
            """UPDATE a2a_negotiation
               SET state='MERCHANT_CONFIRMED', resolution=%s::jsonb, updated=now()
               WHERE id=%s RETURNING *""",
            (json.dumps(res, ensure_ascii=False), neg_id),
        ).fetchone()
    return _format_neg(updated, store["name"])
