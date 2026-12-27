import asyncio
import json
import os
from typing import Literal, Annotated
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException, Request, Response, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, model_validator
from psycopg.types.json import Jsonb

from . import actions, auth, observability, policy, service_cases, ticket_inbox
from .shopping import router as shopping_router
from .attachments import router as attachments_router
from .product_images import router as product_images_router
from .rate_limit import enforce_rate_limit
from .a2a import router as a2a_router
from .memory import router as memory_router
from .notifications import router as notifications_router
from .rig_architect import router as rig_architect_router
from .comparator import router as comparator_router
from .trial_bookings import router as trial_bookings_router
from .gear_kg import router as gear_kg_router
from .ace_playbook import router as ace_playbook_router
from .ucp_protocol import router as ucp_protocol_router
from .a2ui import router as a2ui_router
from .arag_feed import router as arag_feed_router
from .mcp_streamable import router as mcp_streamable_router
from .mobile_auth import router as mobile_auth_router
from .semantic_catalog import router as semantic_catalog_router
from .account import router as account_router
from .guardrails import otel_genai_traces
from .vision import router as vision_router
from .reviews import router as reviews_router
from .shipping import router as shipping_router
from .storefront import router as catalog_router
from .client import call
from .merchants import merchant_backend, router as merchant_router
from .config import ROOT
from .contracts import BusinessError, ReasonCode, StrictModel
from .db import Scope, db, digest, emit, scope

app = FastAPI(title="CC Shop · 器乐商城", docs_url=None, redoc_url=None)


app.include_router(semantic_catalog_router)
app.include_router(catalog_router)
app.include_router(shopping_router)
app.include_router(attachments_router)
app.include_router(merchant_router)
app.include_router(product_images_router)
app.include_router(shipping_router)
app.include_router(reviews_router)
app.include_router(account_router)
app.include_router(vision_router)
app.include_router(a2a_router)
app.include_router(mobile_auth_router)
app.include_router(memory_router)
app.include_router(notifications_router)
app.include_router(rig_architect_router)
app.include_router(comparator_router)
app.include_router(trial_bookings_router)
app.include_router(gear_kg_router)
app.include_router(ace_playbook_router)
app.include_router(ucp_protocol_router)
app.include_router(a2ui_router)
app.include_router(arag_feed_router)
app.include_router(mcp_streamable_router)


@app.exception_handler(BusinessError)
async def business(request, exc):
    return JSONResponse(
        {"detail": str(exc), "code": exc.code},
        status_code=404 if exc.code == "NOT_FOUND" else 409,
    )


NATIVE_APP_ORIGINS = {
    "capacitor://localhost",
    "ionic://localhost",
    "tauri://localhost",
    "https://tauri.localhost",
    "http://tauri.localhost",
    "http://localhost",
    "https://localhost",
    "http://127.0.0.1",
    "http://localhost:5173",
    "http://localhost:1420",
}


def _is_native_app_cors_allowed(req, origin: str | None) -> bool:
    if not origin or origin not in NATIVE_APP_ORIGINS:
        return False
    if req.method == "OPTIONS":
        return True
    if req.url.path.startswith("/api/v1/auth/") or req.url.path == "/api/v1/app/version":
        return True
    if req.headers.get("authorization", "").startswith("Bearer "):
        return True
    if req.method in ("GET", "HEAD") and req.url.path.startswith("/api/catalog"):
        return True
    return False


@app.middleware("http")
async def trusted_origin(req, next_handler):
    origin = req.headers.get("origin")
    native_cors = _is_native_app_cors_allowed(req, origin)
    if req.method == "OPTIONS" and native_cors:
        return Response(
            status_code=204,
            headers={
                "Access-Control-Allow-Origin": origin,
                "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
                "Access-Control-Allow-Headers": "Authorization, Content-Type, X-AfterCare-Context",
                "Access-Control-Max-Age": "600",
                "Vary": "Origin",
            },
        )
    if (
        req.method not in ("GET", "HEAD")
        and origin
        and origin != os.getenv("PUBLIC_ORIGIN", "http://localhost:8780")
        and not native_cors
    ):
        return JSONResponse({"detail": "请求来源不匹配"}, status_code=403)
    response = await next_handler(req)
    if native_cors and origin:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Expose-Headers"] = "X-AfterCare-Context"
        response.headers["Vary"] = "Origin"
    context = getattr(req.state, "aftercare_context", None)
    if context:
        response.headers["X-AfterCare-Context"] = context
    path = req.url.path
    if path.startswith("/assets/"):
        response.headers.setdefault("Cache-Control", "public, max-age=31536000, immutable")
    elif path.startswith("/samples/"):
        response.headers.setdefault("Cache-Control", "public, max-age=86400")
    else:
        response.headers.setdefault("Cache-Control", "no-store")
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


class Login(StrictModel):
    name: str = Field(max_length=64)
    password: str = Field(max_length=256)
    shop: Literal["mall", "reference"] = "mall"


@app.get("/api/default-shop")
def default_shop():
    from .doctor import active

    return {"shop": active()}


@app.post("/api/login")
def login(data: Login, request: Request, response: Response):
    enforce_rate_limit(request, "auth_login", 20, detail="登录尝试过于频繁，请 1 分钟后再试", exempt_direct_local=True)
    auth.set_session_cookie(
        response,
        auth.login(
            data.name, data.password, data.shop, request.cookies.get("aftercare")
        ),
    )
    return {"ok": True}


@app.post("/api/logout")
def logout(req: Request, response: Response, user=Depends(auth.session)):
    with db() as c:
        c.execute(
            "DELETE FROM session WHERE digest=%s", (digest(req.cookies["aftercare"]),)
        )
    response.delete_cookie("aftercare")
    return {"ok": True}


@app.get("/api/model-status")
def model_status(user=Depends(auth.session)):
    from .model_status import status

    return status()


@app.get("/api/me")
def me(user=Depends(auth.session)):
    with db() as c:
        shops = c.execute(
            "SELECT shop FROM binding WHERE owner=%s", (user["owner"],)
        ).fetchall()
    return dict(
        **user,
        bound=[r["shop"] for r in shops],
        model_ready=all(
            os.getenv(k) for k in ("LLM_BASE_URL", "MODEL_KEY_CONFIGURED", "LLM_MODEL")
        ),
    )


def customer(user=Depends(auth.session)):
    if user["role"] != "customer":
        raise HTTPException(403, "需要顾客身份")
    return scope(user["owner"], user["shop"])


def operator(user=Depends(auth.session)):
    if user["role"] != "operator":
        raise HTTPException(403, "需要操作员身份")
    return user


@app.post("/api/tool-token")
def issue_token(s: Scope = Depends(customer)):
    return {"token": auth.token(s.owner, s.shop, agent=True), "expires_in": 1800}


@app.post("/api/tools/{name}")
async def tool(name: str, body: dict, s: Scope = Depends(customer)):
    allow = {
        "search_orders",
        "search_products",
        "compare_products",
        "get_cart",
        "apply_cart_command",
        "get_cart_command",
        "browse_shopping_ideas",
        "prepare_cart_addition",
        "get_order_service_status",
        "append_service_message",
        "get_product",
        "cancel_return_draft",
        "get_order",
        "list_after_sales",
        "search_after_sales_records",
        "get_after_sales_application",
        "search_after_sales_policy",
        "prepare_return_application",
        "check_return_eligibility",
        "get_action",
        "commit_return_application",
        "create_handoff",
        "create_service_request",
        "list_service_requests",
        "search_service_requests",
        "get_service_request",
    }
    if name not in allow:
        raise HTTPException(404)
    try:
        result = await call(s.owner, s.shop, name, body)
    except (ValueError, ExceptionGroup) as exc:
        raise HTTPException(422, "工具调用失败，请核对输入或服务") from exc
    if not result["ok"]:
        return JSONResponse(
            {"detail": result["error"]["message"], "code": result["error"]["code"]},
            status_code=409,
        )
    return result["data"]


@app.get("/api/confirm/{ref}")
def read(ref: UUID, s: Scope = Depends(customer)):
    return actions.get(s, ref)


class Decision(StrictModel):
    version: int
    hash: str
    approve: bool


@app.post("/api/confirm/{ref}")
def confirm(ref: UUID, d: Decision, s: Scope = Depends(customer)):
    return actions.decide(s, ref, d.version, d.hash, d.approve)


@app.get("/api/return-progress/{ref}")
def return_progress(ref: int, s: Scope = Depends(customer)):
    if s.shop != "mall" or not 0 < ref <= 9223372036854775807:
        raise HTTPException(404, "没有找到本人的售后申请")
    return merchant_backend("return_history", "return_history", {"member": s.member, "id": ref})


@app.get("/api/service-categories")
def service_categories():
    return [
        {"code": key, "title": value[0], "description": value[1]}
        for key, value in service_cases.CATEGORIES.items()
        if key != "RETURN_REVIEW"
    ]


@app.get("/api/after-sales-page")
async def after_sales_page(
    kind: Literal["applications", "tasks"] = "applications",
    keyword: str = Query(default="", max_length=80),
    status: Literal["all", "todo", "progress", "done"] = "all",
    cursor: str | None = Query(default=None, max_length=1024),
    limit: int = Query(default=20, ge=1, le=50),
    order_ref: str | None = Query(default=None, min_length=1, max_length=64),
    s: Scope = Depends(customer),
):
    try:
        result = await call(
            s.owner,
            s.shop,
            "search_after_sales_records",
            {
                "kind": kind,
                "keyword": keyword,
                "status": status,
                "cursor": cursor,
                "limit": limit,
                "order_ref": order_ref,
            },
        )
    except (ValueError, ExceptionGroup) as exc:
        raise HTTPException(503, "售后记录暂时无法读取，请稍后重试") from exc
    if not result.get("ok"):
        error = result.get("error") or {}
        if error.get("retryable"):
            raise HTTPException(503, error.get("message", "商城暂时无法读取"))
        raise BusinessError(
            error.get("code", "READ_FAILURE"),
            error.get("message", "暂时无法读取售后记录"),
        )
    return result["data"]


@app.get("/api/ticket-inbox")
def own_inbox(
    keyword: str = Query(default="", max_length=80),
    status: ticket_inbox.Status = "ALL",
    category: str = Query(default="ALL", max_length=32),
    cursor: str | None = Query(default=None, max_length=1024),
    limit: int = Query(default=20, ge=1, le=50),
    s: Scope = Depends(customer),
):
    return ticket_inbox.page(
        s, keyword=keyword, status=status, category=category, cursor=cursor, limit=limit
    )


@app.get("/api/ops/ticket-inbox")
def operator_inbox(
    keyword: str = Query(default="", max_length=80),
    status: ticket_inbox.Status = "ALL",
    category: str = Query(default="ALL", max_length=32),
    shop: Literal["mall", "reference"] | None = None,
    owner: str | None = Query(default=None, min_length=1, max_length=64),
    cursor: str | None = Query(default=None, max_length=1024),
    limit: int = Query(default=20, ge=1, le=50),
    u=Depends(operator),
):
    return ticket_inbox.page(
        None,
        keyword=keyword,
        status=status,
        category=category,
        cursor=cursor,
        limit=limit,
        shop=shop,
        owner=owner,
    )


@app.get("/api/tickets")
def own_tickets(s: Scope = Depends(customer)):
    return service_cases.listing(s)


@app.get("/api/tickets/{ref}")
def own_ticket(ref: UUID, s: Scope = Depends(customer)):
    return service_cases.get(s, ref)


@app.get("/api/tickets/{ref}/updates")
def ticket_updates(
    ref: UUID,
    version: int = Query(default=0, ge=0, le=2147483647),
    s: Scope = Depends(customer),
):
    return service_cases.updates(s, ref, version)


@app.get("/api/tickets/{ref}/messages")
def ticket_history(
    ref: UUID,
    before: int | None = Query(default=None, ge=1, le=9223372036854775807),
    limit: int = Query(default=50, ge=1, le=100),
    s: Scope = Depends(customer),
):
    return service_cases.messages(s, ref, before, limit)


@app.get("/api/ops/ticket/{ref}/messages")
def operator_ticket_history(
    ref: UUID,
    before: int | None = Query(default=None, ge=1, le=9223372036854775807),
    limit: int = Query(default=50, ge=1, le=100),
    u=Depends(operator),
):
    return service_cases.messages(None, ref, before, limit)


class ServiceRequest(StrictModel):
    category: service_cases.Category
    description: str = Field(min_length=1, max_length=1500)
    order_item_ref: str | None = Field(
        default=None, max_length=64, pattern=r"^[A-Za-z0-9-]+$"
    )


@app.post("/api/tickets")
async def service_request(d: ServiceRequest, s: Scope = Depends(customer)):
    if not d.description.strip():
        raise HTTPException(422, "请填写问题说明")
    # Browser and Agent both use the same independently authenticated MCP service.
    result = await call(s.owner, s.shop, "create_service_request", d.model_dump())
    if not result.get("ok"):
        error = result.get("error") or {}
        raise BusinessError(
            error.get("code", "SERVICE_FAILURE"),
            error.get("message", "暂时无法登记服务单"),
        )
    return result["data"]


class Reply(StrictModel):
    message: str = Field(min_length=1, max_length=1500)
    message_id: UUID


@app.post("/api/tickets/{ref}/messages")
def ticket_reply(ref: UUID, d: Reply, s: Scope = Depends(customer)):
    if not d.message.strip():
        raise HTTPException(422, "请填写补充说明")
    return service_cases.reply(s, ref, d.message, d.message_id)


@app.get("/api/ops/ticket/{ref}")
def ops_ticket(ref: UUID, u=Depends(operator)):
    with db() as c:
        return service_cases.public(c, service_cases.detail(c, ref), True)


class ServiceUpdate(StrictModel):
    version: int = Field(ge=1)
    status: Literal["OPEN", "IN_PROGRESS", "RESOLVED"]
    note: str = Field(default="", max_length=500)
    response: str = Field(default="", max_length=1500)
    message_id: UUID
    review_decision: Literal["PENDING", "ALLOW", "DECLINE"] | None = None


@app.post("/api/ops/ticket/{ref}")
def ops_service_update(ref: UUID, d: ServiceUpdate, u=Depends(operator)):
    return service_cases.update(
        ref,
        u["owner"],
        d.version,
        d.status,
        d.note,
        d.response,
        d.message_id,
        d.review_decision,
    )


class Feedback(StrictModel):
    event_id: int = Field(gt=0)
    rating: Literal[-1, 1]
    comment: str = Field(default="", max_length=500)


@app.post("/api/feedback")
def customer_feedback(d: Feedback, s: Scope = Depends(customer)):
    from .feedback import save

    return save(s, d.event_id, d.rating, d.comment)


@app.get("/api/chats/{chat}/feedback")
def read_feedback(chat: UUID, s: Scope = Depends(customer)):
    from .feedback import listing

    return listing(s, chat)


@app.get("/api/ops/quality")
def service_quality(u=Depends(operator)):
    from .feedback import quality

    return quality()


@app.get("/api/chats")
def chats(s: Scope = Depends(customer)):
    with db() as c:
        return c.execute(
            "SELECT id,title,created FROM chat WHERE owner=%s AND shop=%s ORDER BY created DESC",
            (s.owner, s.shop),
        ).fetchall()


class CustomerIntent(StrictModel):
    kind: Literal["compare", "cart_preview", "product_detail", "product_question"]
    product_ids: list[int] = Field(min_length=1, max_length=3)
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    quantity: int = Field(default=1, ge=1, le=99)

    @model_validator(mode="after")
    def selection(self):
        ids = self.product_ids
        if any(i <= 0 for i in ids) or len(set(ids)) != len(ids):
            raise ValueError("商品选择无效")
        if (self.kind == "compare" and len(ids) < 2) or (
            self.kind != "compare" and len(ids) != 1
        ):
            raise ValueError("请核对选择的商品数量")
        return self


class AfterSalesIntent(StrictModel):
    kind: Literal["application_status", "action_status", "service_status"]
    record_ref: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9-]+$")

    @model_validator(mode="after")
    def reference(self):
        if self.kind in {"action_status", "service_status"}:
            UUID(self.record_ref)
        return self


class HandoffIntent(StrictModel):
    kind: Literal["handoff_request"]
    product_id: int | None = Field(default=None, gt=0)
    sku: str | None = Field(default=None, min_length=1, max_length=64)


class ItemAfterSalesIntent(StrictModel):
    kind: Literal["item_after_sales"]


class Message(StrictModel):
    customer_intent: (
        Annotated[
            CustomerIntent | AfterSalesIntent | HandoffIntent | ItemAfterSalesIntent,
            Field(discriminator="kind"),
        ]
        | None
    ) = None
    message: str = Field(min_length=1, max_length=1500)
    message_id: UUID
    draft_reason_code: ReasonCode | None = None
    chat: UUID | None = None
    order_item_ref: str | None = Field(
        default=None, max_length=64, pattern=r"^[A-Za-z0-9-]+$"
    )


@app.post("/api/messages")
def message(m: Message, s: Scope = Depends(customer)):
    with db() as c:
        prior = c.execute(
            "SELECT j.chat FROM job j JOIN chat h ON j.chat=h.id WHERE j.id=%s AND h.owner=%s AND h.shop=%s",
            (m.message_id, s.owner, s.shop),
        ).fetchone()
        if prior:
            return prior
        if m.draft_reason_code and (
            len(m.message) > 200 or not m.chat and not m.order_item_ref
        ):
            raise HTTPException(422, "请选择订单商品，并填写 200 字以内的原因。")
        chat = m.chat or uuid4()
        if m.chat:
            own_chat(c, s, chat)
            if (
                m.draft_reason_code
                and not c.execute(
                    "SELECT order_item_ref FROM chat WHERE id=%s", (chat,)
                ).fetchone()["order_item_ref"]
            ):
                raise HTTPException(422, "请从订单中选择要申请的商品。")
        else:
            c.execute(
                "INSERT INTO chat(id,owner,shop,title,order_item_ref) VALUES(%s,%s,%s,%s,%s)",
                (chat, s.owner, s.shop, m.message[:32], m.order_item_ref),
            )
        c.execute(
            "INSERT INTO job(id,chat,input,draft_reason_code,customer_intent) VALUES(%s,%s,%s,%s,%s)",
            (
                m.message_id,
                chat,
                m.message,
                m.draft_reason_code,
                Jsonb(m.customer_intent.model_dump()) if m.customer_intent else None,
            ),
        )
        emit(
            c,
            s,
            "user",
            {
                "message": ("申请整项退货：" + m.message)
                if m.draft_reason_code
                else m.message
            },
            chat,
        )
        return {"chat": chat}


def own_chat(c, s, chat):
    if not c.execute(
        "SELECT id FROM chat WHERE id=%s AND owner=%s AND shop=%s",
        (chat, s.owner, s.shop),
    ).fetchone():
        raise HTTPException(404, "未找到会话")


@app.get("/api/chats/{chat}/events")
def events(
    chat: UUID,
    req: Request,
    stream: bool = False,
    after: int = 0,
    s: Scope = Depends(customer),
):
    def batch(cursor):
        with db() as c:
            own_chat(c, s, chat)
            return c.execute(
                "SELECT id,kind,body,created FROM event WHERE owner=%s AND shop=%s AND chat=%s AND id>%s ORDER BY id LIMIT 250",
                (s.owner, s.shop, chat, cursor),
            ).fetchall()

    data = batch(after)
    if not stream:
        return data

    async def feed():
        cursor = max(after, int(req.headers.get("last-event-id", "0")))
        while not await req.is_disconnected():
            try:
                auth.session(req)
            except HTTPException:
                return
            for r in batch(cursor):
                cursor = r["id"]
                yield f"id: {cursor}\ndata: {json.dumps(jsonable_encoder(r), ensure_ascii=False)}\n\n"
            yield ": heartbeat\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(feed(), media_type="text/event-stream")


def _run_privileged_helper(module: str, arg: str):
    """Run isolated local demo/reconcile module without exposing merchant secrets to web."""
    import subprocess
    import sys

    if os.getenv("LOCAL_SHOP_DEMO") != "1":
        raise HTTPException(403, "仅本地演示模式启用该运维演练入口")
    env = {k: v for k, v in os.environ.items() if k != "AFTERCARE_ROLE"}
    proc = subprocess.run(
        [sys.executable, "-m", module, arg],
        check=False,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    if proc.returncode != 0:
        raise HTTPException(
            500, (proc.stderr or proc.stdout or "执行失败").strip()[-300:]
        )
    return json.loads(proc.stdout)


@app.get("/api/policy-explorer")
def policy_explorer(
    q: str = Query(default="7天无理由退货", min_length=1, max_length=120),
    shop: Literal["mall", "reference"] = "mall",
    category: Literal["", "all", "*", "digital", "daily", "home"] = "",
    limit: int = Query(default=5, ge=1, le=10),
):
    return policy.search_explained(shop, q, category=category or None, limit=limit)


@app.get("/api/ops/metrics")
def ops_metrics(u=Depends(operator)):
    return observability.metrics()


@app.get("/api/ops/camel-audit")
def ops_camel_audit(u=Depends(operator)):
    from .camel_security import camel_audit_summary

    return camel_audit_summary()


@app.get("/api/ops/cache-stats")
def ops_cache_stats(u=Depends(operator)):
    from .semantic_cache import cache_stats

    return cache_stats()


@app.get("/api/ops/critic")
def ops_critic(u=Depends(operator)):
    from .critic import critic_summary

    return critic_summary()


@app.post("/api/ops/run-eval")
async def ops_run_eval(u=Depends(operator)):
    from .agent_eval import run_live_agent_eval

    return await asyncio.to_thread(run_live_agent_eval)


@app.get("/api/ops/eval-otel")
async def ops_eval_otel(u=Depends(operator)):
    from .agent_eval import build_otel_evaluation_export, run_live_agent_eval

    res = await asyncio.to_thread(run_live_agent_eval)
    return build_otel_evaluation_export(res)


@app.get("/api/ops/otel-traces")
def ops_otel_traces(
    limit: int = Query(default=30, ge=5, le=100),
    u=Depends(operator),
):
    return otel_genai_traces(limit=limit)


@app.get("/api/ops/actions")
def ops_actions(
    state: str = Query(default="ALL", max_length=32),
    shop: Literal["ALL", "mall", "reference"] = "ALL",
    limit: int = Query(default=40, ge=1, le=100),
    u=Depends(operator),
):
    return observability.action_ledger(state=state, shop=shop, limit=limit)


@app.get("/api/ops/traces/{chat}")
def ops_trace(chat: UUID, u=Depends(operator)):
    return observability.chat_trace(chat)


@app.post("/api/ops/reconcile")
async def ops_reconcile(u=Depends(operator)):
    return await asyncio.to_thread(
        _run_privileged_helper, "aftercare.observability", "reconcile"
    )


@app.post("/api/ops/recovery-lab/{scenario}")
async def ops_recovery_lab(
    scenario: Literal["receipt-loss", "tamper-guard", "concurrent-idempotency"],
    u=Depends(operator),
):
    return await asyncio.to_thread(
        _run_privileged_helper, "aftercare.recovery_lab", scenario
    )


@app.get("/api/ops/{tab}")
def ops(tab: Literal["tickets", "events", "reports"], u=Depends(operator)):
    with db() as c:
        if tab == "tickets":
            return c.execute(
                "SELECT * FROM ticket ORDER BY created DESC LIMIT 100"
            ).fetchall()
        if tab == "events":
            return c.execute(
                "SELECT * FROM event ORDER BY created DESC LIMIT 100"
            ).fetchall()
    report = ROOT / "artifacts/eval-results.json"
    return json.loads(report.read_text()) if report.exists() else []


class TicketUpdate(StrictModel):
    status: Literal["OPEN", "IN_PROGRESS", "RESOLVED"]
    note: str = Field(max_length=500)


@app.post("/api/ops/tickets/{ref}")
def update_ticket(ref: UUID, d: TicketUpdate, u=Depends(operator)):
    with db() as c:
        service_cases.detail(c, ref)
    raise BusinessError("VERSION_REQUIRED", "请使用带工单版本和公开回复的处理入口")


dist = ROOT / "apps/web/dist"
app.mount(
    "/assets", StaticFiles(directory=dist / "assets", check_dir=False), name="assets"
)
app.mount(
    "/samples", StaticFiles(directory=dist / "samples", check_dir=False), name="samples"
)
app.mount(
    "/icons", StaticFiles(directory=dist / "icons", check_dir=False), name="icons"
)


@app.get("/manifest.webmanifest")
def pwa_manifest():
    f = dist / "manifest.webmanifest"
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f, media_type="application/manifest+json")


@app.get("/sw.js")
def pwa_sw():
    f = dist / "sw.js"
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f, media_type="application/javascript")


@app.get("/")
@app.get("/products/{ref}")
@app.get("/shops/{ref}")
@app.get("/orders")
@app.get("/account")
@app.get("/categories")
@app.get("/bag")
@app.get("/checkout")
@app.get("/returns")
@app.get("/service")
@app.get("/support")
@app.get("/policy")
@app.get("/console")
@app.get("/merchant")
@app.get("/confirm/{ref}")
def index(ref: str = ""):
    if not (dist / "index.html").exists():
        raise HTTPException(503, "请先构建前端")
    return FileResponse(dist / "index.html")
