"""Merchant onboarding and live, store-specific Agent authorization."""

import json
import re
import os
import subprocess
import sys
from typing import Annotated, Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from psycopg.types.json import Jsonb
from pydantic import Field, StringConstraints

from . import auth, policy
from .config import ROOT, required
from .contracts import BusinessError, StrictModel
from .db import db

router = APIRouter(prefix="/api/merchant")
LoginName = Annotated[str, StringConstraints(min_length=4, max_length=40, pattern=r"^[a-z0-9_-]+$")]
StoreName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=64)]
Contact = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")]
Permission = Literal["catalog_read", "order_read", "return_prepare", "return_submit", "service_request", "cart_write"]
REVOKED_SUBMISSION = {
    "code": "MERCHANT_PERMISSION_DENIED",
    "message": "店铺当前未授权 Agent 提交退货。你可以从买家售后入口重新申请。",
    "next_step": "打开该商品的买家售后入口",
}

TOOL_PERMISSIONS = {
    "search_products": "catalog_read",
    "browse_shopping_ideas": "catalog_read",
    "get_product": "catalog_read",
    "compare_products": "catalog_read",
    "search_orders": "order_read",
    "get_order": "order_read",
    "get_order_service_status": "order_read",
    "get_cart": "order_read",
    "search_after_sales_records": "order_read",
    "list_after_sales": "order_read",
    "get_after_sales_application": "order_read",
    "get_action": "order_read",
    "search_after_sales_policy": "return_prepare",
    "check_return_eligibility": "return_prepare",
    "prepare_return_application": "return_prepare",
    "cancel_return_draft": "return_prepare",
    "commit_return_application": "return_submit",
    "create_handoff": "service_request",
    "create_service_request": "service_request",
    "search_service_requests": "service_request",
    "list_service_requests": "service_request",
    "get_service_request": "service_request",
    "append_service_message": "service_request",
    "get_cart_command": "cart_write",
    "prepare_cart_addition": "cart_write",
    "apply_cart_command": "cart_write",
}


class Register(StrictModel):
    username: LoginName
    password: str = Field(min_length=12, max_length=128)
    name: StoreName
    contact_email: Contact


class Profile(StrictModel):
    name: StoreName
    contact_email: Contact
    version: int = Field(ge=1)
    pickup_address: str = Field(default="", max_length=160)
    pickup_hours: str = Field(default="", max_length=64)
    pickup_phone: str = Field(default="", max_length=32)


class Review(StrictModel):
    decision: Literal["approve", "reject"]
    shop: Literal["mall", "reference"] | None = None
    note: str = Field(default="", max_length=500)
    manages_legacy_catalog: bool = False


class Grant(StrictModel):
    enabled: bool
    permissions: list[Permission] = Field(max_length=6)
    version: int = Field(ge=1)


SessionUser = Annotated[dict, Depends(auth.session)]


def merchant(user: SessionUser):
    if user["role"] != "merchant":
        raise HTTPException(403, "请使用商家账号")
    return user


def reviewer(user: SessionUser):
    if user["role"] != "operator":
        raise HTTPException(403, "需要平台审核权限")
    return user


MerchantUser = Annotated[dict, Depends(merchant)]
Reviewer = Annotated[dict, Depends(reviewer)]


def store_for(connection, owner, lock=False):
    sql = "SELECT * FROM merchant_store WHERE owner=%s"
    row = connection.execute(sql + (" FOR UPDATE" if lock else ""), (owner,)).fetchone()
    if not row:
        raise HTTPException(404, "商家资料不存在")
    return row


def record(connection, store, actor, kind, details):
    connection.execute(
        "INSERT INTO merchant_audit(store_id,actor,kind,details) VALUES (%s,%s,%s,%s)",
        (store["id"], actor, kind, Jsonb(details)),
    )


@router.post("/register", status_code=201)
def register(data: Register, request: Request, response: Response):
    from .rate_limit import enforce_rate_limit
    enforce_rate_limit(request, "merchant_register", 8, detail="入驻申请过于频繁，请稍后再试", exempt_direct_local=True)
    password_hash = auth.hasher.hash(data.password)
    with db() as connection:
        auth.register_account(connection, data.username, password_hash, "merchant")
        row = connection.execute(
            "INSERT INTO merchant_store(owner,name,contact_email) VALUES (%s,%s,%s) RETURNING id,status",
            (data.username, data.name, data.contact_email),
        ).fetchone()
        record(connection, row, data.username, "REGISTERED", {})
        token = auth.create_session(connection, data.username, "mall", request.cookies.get("aftercare"))
    auth.set_session_cookie(response, token)
    return row


@router.get("/store")
def my_store(user: MerchantUser):
    with db() as connection:
        return store_for(connection, user["owner"])


@router.post("/profile")
def profile(data: Profile, user: MerchantUser):
    from .amap import geocode_address

    addr = data.pickup_address.strip()
    hours = data.pickup_hours.strip()
    phone = data.pickup_phone.strip()
    with db() as connection:
        store = store_for(connection, user["owner"], lock=True)
        if store["version"] != data.version:
            raise HTTPException(409, "资料已更新，请刷新后重试")
        prev_addr = (store.get("pickup_address") or "").strip()
        city = store.get("pickup_city") or ""
        loc = store.get("pickup_location") or ""
        if not addr:
            city, loc = "", ""
        elif addr != prev_addr or not loc:
            geo = geocode_address(addr)
            if geo and geo.get("location"):
                loc = geo["location"]
                city = geo.get("city") or geo.get("province") or city
        row = connection.execute(
            """UPDATE merchant_store
               SET name=%s, contact_email=%s,
                   pickup_address=%s, pickup_city=%s, pickup_location=%s,
                   pickup_hours=%s, pickup_phone=%s,
                   version=version+1
               WHERE id=%s RETURNING *""",
            (data.name, data.contact_email, addr, city, loc, hours, phone, store["id"]),
        ).fetchone()
        record(connection, row, user["owner"], "PROFILE_UPDATED", {"has_pickup_location": bool(loc)})
    return row


@router.get("/applications")
def applications(user: Reviewer):
    with db() as connection:
        return connection.execute(
            "SELECT id,owner,name,status,shop,note,created,manages_legacy_catalog FROM merchant_store "
            "ORDER BY (status='PENDING') DESC, created DESC LIMIT 100"
        ).fetchall()


@router.post("/applications/{store_id}")
def review(store_id: UUID, data: Review, user: Reviewer):
    if (data.shop is None) != (data.decision == "reject"):
        raise HTTPException(422, "通过时请选择已接入的商城，驳回时无需绑定")
    if data.manages_legacy_catalog and data.shop != "mall":
        raise HTTPException(422, "只有 CC Shop 主商城可以分配现有自营目录")
    with db() as connection:
        # The reference connection and incumbent demo catalog each have one owner.
        connection.execute("SELECT pg_advisory_xact_lock(19518074)")
        row = connection.execute(
            "SELECT id,status FROM merchant_store WHERE id=%s FOR UPDATE", (store_id,)
        ).fetchone()
        if not row:
            raise HTTPException(404, "申请不存在")
        if row["status"] != "PENDING":
            raise HTTPException(409, "申请已经审核")
        if data.shop and connection.execute(
            """SELECT 1 FROM merchant_store WHERE shop=%s AND
               (shop='reference' OR (manages_legacy_catalog AND %s))""",
            (data.shop, data.manages_legacy_catalog),
        ).fetchone():
            raise HTTPException(409, "所选参考商店或自营目录已绑定到其他商家")
        status = "APPROVED" if data.decision == "approve" else "REJECTED"
        connection.execute(
            """UPDATE merchant_store SET status=%s,shop=%s,note=%s,
               manages_legacy_catalog=%s,version=version+1 WHERE id=%s""",
            (status, data.shop, data.note, data.manages_legacy_catalog, store_id),
        )
        record(connection, row, user["owner"], status, {
            "shop": data.shop, "manages_legacy_catalog": data.manages_legacy_catalog,
        })
    return {"status": status}


@router.post("/agent/apply")
def apply_agent(user: MerchantUser):
    with db() as connection:
        store = store_for(connection, user["owner"], lock=True)
        if store["status"] != "APPROVED":
            raise HTTPException(409, "店铺审核通过后可申请开通 Agent")
        if store["agent_requested_at"]:
            return store
        row = connection.execute(
            "UPDATE merchant_store SET agent_requested_at=now(),version=version+1 WHERE id=%s RETURNING *",
            (store["id"],),
        ).fetchone()
        record(connection, row, user["owner"], "AGENT_REQUESTED", {})
        return row


@router.post("/agent")
def update_agent(data: Grant, user: MerchantUser):
    grants = set(data.permissions)
    if ("return_prepare" in grants and "order_read" not in grants) or (
        "return_submit" in grants and not {"order_read", "return_prepare"} <= grants
    ):
        raise HTTPException(422, "提交申请需要同时授权订单查询和生成退货方案")
    with db() as connection:
        # Confirm and commit also lock the action before checking the store.
        # A submitted or uncertain operation must retain its reconciliation key.
        pending = []
        if not data.enabled or "return_submit" not in grants:
            pending = connection.execute(
                """SELECT id FROM action WHERE merchant_store_id=(
                       SELECT id FROM merchant_store WHERE owner=%s
                   ) AND initiated_by_agent AND state IN ('WAITING_APPROVAL','APPROVED')
                     AND expires>now() ORDER BY id FOR UPDATE""",
                (user["owner"],),
            ).fetchall()
        store = store_for(connection, user["owner"], lock=True)
        if store["status"] != "APPROVED" or not store["agent_requested_at"]:
            raise HTTPException(409, "请先申请开通 Agent")
        if store["version"] != data.version:
            raise HTTPException(409, "权限已更新，请刷新后重试")
        row = connection.execute(
            "UPDATE merchant_store SET agent_enabled=%s,permissions=%s,version=version+1 "
            "WHERE id=%s RETURNING *",
            (data.enabled, sorted(grants), store["id"]),
        ).fetchone()
        stopped = 0
        if pending and store["agent_enabled"] and "return_submit" in store["permissions"]:
            stopped = connection.execute(
                """WITH stopped AS (
                       UPDATE action SET state='REJECTED',last_error=%s
                       WHERE id=ANY(%s::uuid[]) AND merchant_store_id=%s
                       RETURNING id,owner,shop,state
                   )
                   INSERT INTO event(owner,shop,kind,body)
                   SELECT owner,shop,'action',jsonb_build_object(
                       'action_ref',id,'state',state,'application',NULL
                   ) FROM stopped""",
                (Jsonb(REVOKED_SUBMISSION), [action["id"] for action in pending], store["id"]),
            ).rowcount
        record(connection, row, user["owner"], "AGENT_GRANTS_CHANGED", {
            "enabled": data.enabled, "permissions": sorted(grants), "stopped_actions": stopped,
        })
    return row


@router.get("/activity")
def activity(user: MerchantUser):
    with db() as connection:
        store = store_for(connection, user["owner"])
        audit = connection.execute(
            "SELECT kind,details,created FROM merchant_audit WHERE store_id=%s ORDER BY id DESC LIMIT 30",
            (store["id"],),
        ).fetchall()
        actions = connection.execute(
            """SELECT id,state,application,created FROM action WHERE shop=%s
               AND (merchant_store_id=%s OR (merchant_store_id IS NULL AND %s))
               ORDER BY created DESC LIMIT 40""",
            (store["shop"], store["id"], store["manages_legacy_catalog"] or store["shop"] == "reference"),
        ).fetchall() if store["status"] == "APPROVED" else []
        return {"audit": audit, "actions": actions}


def dialog_owners(s, category, arguments, connection):
    """Get the stores whose data a tool may use, including the historic demo catalog."""
    if s.shop == "reference":
        return connection.execute(
            "SELECT id,agent_enabled,permissions FROM merchant_store WHERE shop='reference' AND status='APPROVED' FOR SHARE"
        ).fetchall()
    if not connection.execute(
        "SELECT 1 FROM merchant_store WHERE shop='mall' AND status='APPROVED' LIMIT 1"
    ).fetchone():
        return []
    match = {
        "category": category,
        "member": s.member,
        "item": arguments.get("order_item_ref"),
        "order": arguments.get("order_ref"),
        "application": arguments.get("application_ref"),
        "products": arguments.get("product_ids") or (
            [arguments["product_id"]] if arguments.get("product_id") else None
        ),
        "skus": arguments.get("skus"),
        "current_cart": arguments.get("current_cart", False),
        "whole_order": arguments.get("whole_order", False),
    }
    try:
        ids = merchant_backend("scope", "scope", match)["stores"]
    except HTTPException as exc:
        raise BusinessError("MERCHANT_SCOPE_UNAVAILABLE", "暂时无法核对商品所属店铺") from exc
    mapped_ids = {store_id for store_id in ids if store_id is not None}
    owners = connection.execute(
        """SELECT id,agent_enabled,permissions FROM merchant_store WHERE shop='mall' AND status='APPROVED'
           AND (id=ANY(%s::uuid[]) OR (manages_legacy_catalog AND %s)) ORDER BY id FOR SHARE""",
        (sorted(mapped_ids), None in ids),
    ).fetchall()
    if not mapped_ids <= {str(owner["id"]) for owner in owners}:
        raise BusinessError("MERCHANT_SCOPE_UNAVAILABLE", "相关商品的店铺暂不可用")
    return owners


def return_store(s, item, connection):
    owners = dialog_owners(s, "return_prepare", {"order_item_ref": item}, connection)
    if s.agent:
        check_permissions(owners, "return_prepare")
    return owners[0]["id"] if owners else None


def require_tool(s, tool_name, arguments=None, connection=None):
    if tool_name in {"get_shop_capabilities", "list_pickup_stores", "plan_pickup_route", "check_delivery_eta_and_weather", "build_instrument_rig"}:
        return
    if connection is None:
        with db() as check:
            return require_tool(s, tool_name, arguments, check)
    values = dict(arguments or {})
    category = TOOL_PERMISSIONS[tool_name]
    if ref := values.get("action_ref") or values.get("case_ref"):
        row = connection.execute(
            "SELECT item FROM action WHERE id=%s AND owner=%s AND shop=%s AND member=%s",
            (ref, s.owner, s.shop, s.member),
        ).fetchone()
        if row:
            values["order_item_ref"] = row["item"]
    if ref := values.get("ticket_ref"):
        row = connection.execute(
            "SELECT item FROM ticket WHERE id=%s AND owner=%s AND shop=%s",
            (ref, s.owner, s.shop),
        ).fetchone()
        if row and row["item"]:
            values["order_item_ref"] = row["item"]
    if ref := values.get("command_ref"):
        command = connection.execute(
            "SELECT payload,receipt FROM cart_command WHERE id=%s AND owner=%s AND shop=%s",
            (ref, s.owner, s.shop),
        ).fetchone()
        values["current_cart"] = True
        if command:
            receipt = command["receipt"] or {}
            skus = {entry["sku"] for entry in receipt.get("changes", [])}
            if sku := command["payload"].get("sku"):
                skus.add(sku)
            values["skus"] = sorted(skus)
    if tool_name == "get_cart":
        values["current_cart"] = True
    if tool_name == "get_order_service_status":
        values["whole_order"] = True
    owners = dialog_owners(s, category, values, connection)
    check_permissions(owners, category)


def check_permissions(owners, category):
    if any(not row["agent_enabled"] or category not in row["permissions"] for row in owners):
        raise BusinessError(
            "MERCHANT_PERMISSION_DENIED", "相关店铺未授权 Agent 执行此操作", "可指定商品或订单，或使用买家售后入口"
        )


class Inventory(StrictModel):
    id: int = Field(gt=0)
    sku: str = Field(min_length=1, max_length=64)
    stock: int = Field(ge=0, le=100000)
    published: bool
    expected_stock: int = Field(ge=0)
    expected_published: bool
    price_cents: int | None = Field(default=None, gt=0, le=10000000)
    expected_price_cents: int | None = Field(default=None, ge=0)


InstrumentCategory = Literal["吉他与贝斯", "键盘与合成器", "管弦与打击乐", "音频与效果器", "琴弦与配件"]


class ProductDraft(StrictModel):
    request_id: UUID
    name: str = Field(min_length=2, max_length=100)
    brand: str = Field(min_length=1, max_length=64)
    category: InstrumentCategory
    description: str = Field(default="", max_length=240)
    variant: str = Field(min_length=1, max_length=64)
    price_cents: int = Field(gt=0, le=10000000)
    stock: int = Field(ge=0, le=100000)
    published: bool = False


class ProductUpdate(StrictModel):
    name: str = Field(min_length=2, max_length=100)
    brand: str = Field(min_length=1, max_length=64)
    category: InstrumentCategory
    description: str = Field(default="", max_length=240)


class ProductVariant(StrictModel):
    request_id: UUID
    variant: str = Field(min_length=1, max_length=64)
    price_cents: int = Field(gt=0, le=10000000)
    stock: int = Field(ge=0, le=100000)


class ReturnDecision(StrictModel):
    operation_id: UUID
    decision: Literal["approve", "reject", "receive"]
    buyer_note: str = Field(default="", max_length=300)


class OrderReady(StrictModel):
    operation_id: UUID
    buyer_note: str = Field(default="", max_length=300)
    carrier: str = Field(default="", max_length=64)
    tracking_no: str = Field(default="", max_length=64)


def merchant_backend(owner, operation, data=None):
    """Run only merchant catalog operations with the scoped mall credential."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "aftercare.merchant_catalog", owner, operation],
            env={**os.environ, "AFTERCARE_ROLE": "merchant_catalog"},
            cwd=ROOT,
            input=json.dumps(data or {}),
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=12,
            check=True,
        )
        payload = json.loads(result.stdout)
    except (subprocess.SubprocessError, ValueError) as exc:
        raise HTTPException(503, "商城管理服务暂不可用") from exc
    if payload.get("status"):
        raise HTTPException(payload["status"], payload["detail"])
    return payload


@router.get("/catalog")
def catalog_inventory(user: MerchantUser, page: Annotated[int, Query(ge=1, le=2000)] = 1):
    return merchant_backend(user["owner"], "catalog", {"page": page})


@router.get("/orders")
def store_orders(user: MerchantUser, page: Annotated[int, Query(ge=1, le=2000)] = 1):
    return merchant_backend(user["owner"], "orders", {"page": page})


@router.get("/orders/{ref}")
def store_order(ref: int, user: MerchantUser):
    if not 0 < ref <= 9223372036854775807:
        raise HTTPException(404, "没有找到本店的订单明细")
    return merchant_backend(user["owner"], "order", {"id": ref})


@router.post("/orders/{ref}/ready")
def mark_order_ready(ref: int, data: OrderReady, user: MerchantUser):
    if not 0 < ref <= 9223372036854775807:
        raise HTTPException(404, "没有找到本店可备货的订单")
    return merchant_backend(user["owner"], "order_ready", {"id": ref, **data.model_dump(mode="json")})


@router.get("/returns")
def return_queue(
    user: MerchantUser,
    status: Annotated[int | None, Query(ge=0, le=3)] = None,
    keyword: Annotated[str, Query(max_length=80)] = "",
    page: Annotated[int, Query(ge=1, le=2000)] = 1,
):
    return merchant_backend(user["owner"], "returns", {
        "status": status, "keyword": keyword.strip(), "page": page,
    })


@router.post("/returns/{ref}")
def decide_return(ref: int, data: ReturnDecision, user: MerchantUser):
    if not 0 < ref <= 9223372036854775807:
        raise HTTPException(404, "没有找到售后申请")
    if data.decision == "reject" and not data.buyer_note:
        raise HTTPException(422, "请填写向买家说明的拒绝原因")
    return merchant_backend(user["owner"], "return_decision", {"id": ref, **data.model_dump(mode="json")})


@router.post("/catalog")
def update_inventory(data: Inventory, user: MerchantUser):
    if data.price_cents is not None and "expected_price_cents" not in data.model_fields_set:
        raise HTTPException(422, "请核对当前售价后再保存")
    result = merchant_backend(user["owner"], "update", data.model_dump())
    try:
        from . import notifications, semantic_cache

        semantic_cache.invalidate_all()
        notifications.notify_watchers_on_inventory_change(
            product_id=data.id,
            stock=data.stock,
            expected_stock=data.expected_stock,
            price_cents=data.price_cents,
            expected_price_cents=data.expected_price_cents,
            product_name=str((result or {}).get("name") or ""),
        )
    except (OSError, ValueError, RuntimeError, KeyError, TypeError):
        pass
    return result


@router.post("/products", status_code=201)
def create_product(data: ProductDraft, user: MerchantUser):
    return merchant_backend(user["owner"], "create", data.model_dump(mode="json"))


@router.post("/products/{ref}/variants", status_code=201)
def create_variant(ref: int, data: ProductVariant, user: MerchantUser):
    if not 0 < ref <= 9223372036854775807:
        raise HTTPException(404, "没有找到本店的商品")
    return merchant_backend(user["owner"], "variant", {
        "id": ref, **data.model_dump(mode="json"),
    })


@router.get("/overview")
def store_overview(user: MerchantUser):
    return merchant_backend(user["owner"], "overview")


@router.get("/intelligence")
def store_intelligence(user: MerchantUser):
    from .merchant_intel import build_merchant_intelligence

    cat = merchant_backend(user["owner"], "catalog", {"page": 1, "size": 200})
    items = cat.get("items") or [] if isinstance(cat, dict) else []
    sku_low_stock = None
    try:
        copilot_ctx = merchant_backend(user["owner"], "copilot_snapshot")
        if isinstance(copilot_ctx, dict):
            sku_low_stock = copilot_ctx.get("low_stock")
    except Exception:
        sku_low_stock = None
    with db() as c:
        row = c.execute(
            "SELECT id, name FROM merchant_store WHERE owner=%s AND shop='mall'",
            (user["owner"],),
        ).fetchone()
    return build_merchant_intelligence(
        owner=user["owner"],
        store_id=str(row["id"]) if row else "",
        store_name=str(row["name"]) if row else user["owner"],
        catalog_items=items,
        sku_low_stock=sku_low_stock,
    )


@router.post("/products/{ref}")
def update_product(ref: int, data: ProductUpdate, user: MerchantUser):
    if not 0 < ref <= 9223372036854775807:
        raise HTTPException(404, "没有找到本店的商品")
    return merchant_backend(user["owner"], "update_product", {
        "id": ref, **data.model_dump(mode="json"),
    })


class CopilotTurn(StrictModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class CopilotChatRequest(StrictModel):
    messages: list[CopilotTurn] = Field(min_length=1, max_length=16)


class CopyDraftRequest(StrictModel):
    name: str = Field(min_length=2, max_length=100)
    brand: str = Field(min_length=1, max_length=64)
    category: InstrumentCategory
    variant: str = Field(default="标准配置", max_length=64)


class MerchantTicketReply(StrictModel):
    message: str = Field(min_length=1, max_length=1500)
    status: Literal["IN_PROGRESS", "RESOLVED"] = "IN_PROGRESS"


def _call_worker_copilot(body: dict) -> dict:
    try:
        with httpx.Client(trust_env=False, timeout=50) as client:
            r = client.post(
                "http://127.0.0.1:18782/internal/merchant-copilot",
                headers={"X-Internal-Secret": required("TOOL_TOKEN_SECRET")},
                json=jsonable_encoder(body),
            )
            if r.status_code >= 400:
                detail = r.json().get("detail") if "application/json" in r.headers.get("content-type", "") else r.text
                status = r.status_code if r.status_code in (400, 413, 429, 503) else 502
                raise HTTPException(status, detail or "商家 AI 助手暂时不可用")
            return r.json()
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(503, "商家 AI 助手服务暂未响应，请稍后重试") from exc


def _store_tickets(owner: str, store_row: dict):
    scope_data = merchant_backend(owner, "store_ticket_scope")
    order_items = scope_data.get("order_items") or []
    product_ids = [str(pid) for pid in (scope_data.get("product_ids") or [])]
    with db() as connection:
        rows = connection.execute(
            """SELECT t.id, t.owner, t.subject, t.category, t.status, t.item, t.facts,
                      t.created, t.updated,
                      (SELECT body FROM ticket_message m WHERE m.ticket=t.id ORDER BY m.id DESC LIMIT 1) AS last_message,
                      (SELECT role FROM ticket_message m WHERE m.ticket=t.id ORDER BY m.id DESC LIMIT 1) AS last_role
               FROM ticket t
               WHERE t.shop='mall'
                 AND (
                   (cardinality(%s::text[]) > 0 AND t.item = ANY(%s::text[]))
                   OR (cardinality(%s::text[]) > 0 AND COALESCE(t.facts->>'product_id', '') = ANY(%s::text[]))
                   OR (%s AND t.item IS NULL AND COALESCE(t.facts->>'product_id', '') = '')
                 )
               ORDER BY (t.status='OPEN') DESC, t.updated DESC LIMIT 60""",
            (order_items, order_items, product_ids, product_ids, bool(store_row["manages_legacy_catalog"])),
        ).fetchall()
    return rows


def _require_approved_store(owner: str):
    with db() as connection:
        store = connection.execute(
            "SELECT * FROM merchant_store WHERE owner=%s AND status='APPROVED' AND shop='mall'",
            (owner,),
        ).fetchone()
    if not store:
        raise HTTPException(403, "店铺审核通过并绑定商城后方可使用此功能")
    return store


@router.get("/tickets")
def list_merchant_tickets(user: MerchantUser):
    store = _require_approved_store(user["owner"])
    rows = _store_tickets(user["owner"], store)
    return {
        "items": [
            {
                "id": str(r["id"]),
                "buyer": r["owner"],
                "subject": r["subject"],
                "category": r["category"],
                "status": r["status"],
                "item": r["item"],
                "last_message": r["last_message"] or "",
                "last_role": r["last_role"] or "customer",
                "created": r["created"],
                "updated": r["updated"],
            }
            for r in rows
        ]
    }


@router.get("/tickets/{ref}")
def merchant_ticket_detail(ref: UUID, user: MerchantUser):
    store = _require_approved_store(user["owner"])
    allowed_ids = {str(r["id"]) for r in _store_tickets(user["owner"], store)}
    if str(ref) not in allowed_ids:
        raise HTTPException(404, "没有找到属于本店的买家工单")
    with db() as connection:
        row = connection.execute("SELECT * FROM ticket WHERE id=%s", (ref,)).fetchone()
        msgs = connection.execute(
            "SELECT id, author, role, body, created FROM ticket_message WHERE ticket=%s ORDER BY id ASC LIMIT 100",
            (ref,),
        ).fetchall()
    return {
        "id": str(row["id"]),
        "buyer": row["owner"],
        "subject": row["subject"],
        "category": row["category"],
        "status": row["status"],
        "item": row["item"],
        "created": row["created"],
        "updated": row["updated"],
        "messages": [
            {"id": str(m["id"]), "author": m["author"], "role": m["role"], "body": m["body"], "created": m["created"]}
            for m in msgs
        ],
    }


@router.post("/tickets/{ref}/reply")
def reply_merchant_ticket(ref: UUID, data: MerchantTicketReply, user: MerchantUser):
    store = _require_approved_store(user["owner"])
    allowed_ids = {str(r["id"]) for r in _store_tickets(user["owner"], store)}
    if str(ref) not in allowed_ids:
        raise HTTPException(404, "没有找到属于本店的买家工单")
    author = f"{store['name']}（店铺客服）"
    with db() as connection:
        connection.execute(
            """INSERT INTO ticket_message(ticket, message_key, author, role, body)
               VALUES(%s, gen_random_uuid(), %s, 'operator', %s)""",
            (ref, author, data.message.strip()),
        )
        connection.execute(
            "UPDATE ticket SET status=%s, version=version+1, updated=now() WHERE id=%s",
            (data.status, ref),
        )
    return {"ok": True, "status": data.status, "author": author}


@router.post("/copilot/chat")
def merchant_copilot_chat(data: CopilotChatRequest, user: MerchantUser):
    store = _require_approved_store(user["owner"])
    snapshot = merchant_backend(user["owner"], "copilot_snapshot")
    tickets = _store_tickets(user["owner"], store)
    open_tickets = [
        {"id": str(t["id"])[:8], "subject": t["subject"], "status": t["status"], "last_message": (t["last_message"] or "")[:120]}
        for t in tickets
        if t["status"] != "RESOLVED"
    ][:8]
    last_q = data.messages[-1].content
    wants_policy = bool(
        re.search(r"退货|退款|售后|政策|条款|规则|质保|保修|运费|损坏|划痕|验收|纠纷|维权|换货|七天|7天", last_q)
    )
    if wants_policy:
        pol = policy.search_explained("mall", last_q, category="all", limit=4)
        policies = [{"clause": p["clause"], "title": p["title"], "body": p["body"]} for p in pol.get("items", [])]
    else:
        policies = []
    context = {
        "owner": user["owner"],
        "store_name": store["name"],
        "agent_enabled": bool(store["agent_enabled"]),
        "granted_permissions": store["permissions"],
        **snapshot,
        "open_customer_tickets": open_tickets,
    }
    result = _call_worker_copilot({
        "action": "chat",
        "context": context,
        "policies": policies,
        "messages": [m.model_dump() for m in data.messages],
    })
    return {**result, "policies": policies}


@router.post("/copilot/review-return/{ref}")
def merchant_copilot_review_return(ref: int, user: MerchantUser):
    store = _require_approved_store(user["owner"])
    claim = merchant_backend(user["owner"], "return_detail", {"id": ref})
    query_text = f"{claim['category']} {claim['title']} {claim['reason']}"
    pol = policy.search_explained("mall", query_text[:110], category="all", limit=4)
    policies = [{"clause": p["clause"], "title": p["title"], "body": p["body"]} for p in pol.get("items", [])]
    return _call_worker_copilot({
        "action": "review_return",
        "store_name": store["name"],
        "claim": claim,
        "policies": policies,
    })


@router.post("/copilot/draft-copy")
def merchant_copilot_draft_copy(data: CopyDraftRequest, user: MerchantUser):
    _require_approved_store(user["owner"])
    return _call_worker_copilot({"action": "draft_copy", **data.model_dump()})


@router.post("/copilot/draft-ticket-reply/{ref}")
def merchant_copilot_draft_ticket_reply(ref: UUID, user: MerchantUser):
    store = _require_approved_store(user["owner"])
    detail = merchant_ticket_detail(ref, user)
    last_msg = detail["messages"][-1]["body"] if detail["messages"] else detail["subject"]
    pol = policy.search_explained("mall", f"{detail['subject']} {last_msg}"[:110], category="all", limit=3)
    policies = [{"clause": p["clause"], "title": p["title"], "body": p["body"]} for p in pol.get("items", [])]
    return _call_worker_copilot({
        "action": "draft_ticket_reply",
        "store_name": store["name"],
        "ticket": detail,
        "policies": policies,
    })
