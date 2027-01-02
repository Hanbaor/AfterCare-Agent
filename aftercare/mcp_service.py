import asyncio
import logging
from contextlib import asynccontextmanager
import functools
import inspect
from contextvars import ContextVar
from typing import Annotated, Literal
from uuid import UUID

import httpx
import jwt
from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field
from starlette.responses import JSONResponse

from . import actions, policy, service_cases, catalog, assistance
from .auth import verify_token
from .merchants import require_tool
from .service_options import options as service_options
from .commerce import Shop
from .contracts import BusinessError, Intent, ReasonCode, Result, Search, ToolError
from .db import Scope, db, ticket, scope as bound_scope

PARAMETERS = {}


async def strict_arguments(ctx, call_next):
    params = ctx.params or {}
    if ctx.method == "tools/call" and isinstance(params, dict):
        allowed = PARAMETERS.get(params.get("name"))
        args = params.get("arguments", {})
        if allowed is not None and isinstance(args, dict) and set(args) - allowed:
            r = Result(
                ok=False,
                error=ToolError(
                    code="INVALID_ARGUMENT",
                    message="工具包含未声明字段",
                    retryable=False,
                    next_step="删除额外参数",
                ),
            )
            return {
                "content": [{"type": "text", "text": r.model_dump_json()}],
                "structuredContent": r.model_dump(mode="json"),
                "resultType": "complete",
            }
    return await call_next(ctx)


def pending():
    with db() as c:
        return c.execute("""SELECT id,owner,shop FROM action WHERE state IN ('SUBMITTING','UNKNOWN')
        AND lease<=now() ORDER BY lease LIMIT 1""").fetchone()


async def reconcile():
    while True:
        try:
            row = await asyncio.to_thread(pending)
            if row:
                s = await asyncio.to_thread(bound_scope, row["owner"], row["shop"])
                await asyncio.to_thread(actions.commit, s, row["id"])
            else:
                await asyncio.sleep(1)
        except Exception:
            logging.exception("reconciliation failed")
            await asyncio.sleep(3)


@asynccontextmanager
async def lifespan(server):
    task = asyncio.create_task(reconcile())
    try:
        yield {}
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


server = MCPServer(
    "AfterCare",
    version="0.1.0",
    middleware=[strict_arguments],
    instructions="查询已绑定商店。每次退回一个明细的整项数量，批准必须通过可信网页完成。",
)
current: ContextVar[Scope] = ContextVar("verified_principal")
Ref = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9-]+$")]


def tool(read=True, idempotent=True):
    def register(fn):
        signature = inspect.signature(fn)
        PARAMETERS[fn.__name__] = set(signature.parameters)

        @functools.wraps(fn)
        def wrapped(*args, **kwargs):
            try:
                principal = current.get(None)
                if principal and principal.agent:
                    require_tool(principal, fn.__name__, signature.bind(*args, **kwargs).arguments)
                data = fn(*args, **kwargs)
                return Result(ok=True, data=data)
            except BusinessError as exc:
                return Result(
                    ok=False,
                    error=ToolError(
                        code=exc.code,
                        message=str(exc),
                        retryable=False,
                        next_step=exc.next_step,
                    ),
                )
            except httpx.HTTPError:
                return Result(
                    ok=False,
                    error=ToolError(
                        code="READ_RETRYABLE_FAILURE",
                        message="商城暂时不可达",
                        retryable=True,
                        next_step="稍后查询或交接",
                    ),
                )

        return server.tool(
            annotations=ToolAnnotations(
                read_only_hint=read,
                idempotent_hint=idempotent,
                destructive_hint=False,
                open_world_hint=False,
            )
        )(wrapped)

    return register


@tool()
def search_products(
    keyword: Annotated[str, Field(min_length=1, max_length=80)],
    max_price_cents: Annotated[int, Field(ge=0, le=100000000)] | None = None,
    limit: Annotated[int, Field(ge=1, le=6)] = 4,
) -> Result:
    """查询当前商店实际在售商品及 SKU 价格库存。推荐前必须查；不提供的性能/品牌不能编造。"""
    return catalog.search(current.get(), keyword, max_price_cents, limit)


@tool()
def browse_shopping_ideas(
    max_price_cents: Annotated[int, Field(ge=0, le=100000000)] | None = None,
) -> Result:
    """顾客尚未确定商品时，查看本店真实分类的在售示例；不把泛泛购买意愿当成商品关键词。"""
    return catalog.ideas(current.get(), max_price_cents)


@tool()
def get_product(product_id: Annotated[int, Field(gt=0)]) -> Result:
    """核对当前商店商品详情、规格、实时价格和库存；未维护字段不代表已验证。"""
    return catalog.detail(current.get(), product_id)


@tool(False)
def cancel_return_draft(action_ref: UUID) -> Result:
    """撤回本人尚未开始提交的退货方案；提交中/未知/已登记仅回报原状态，不撤销商城申请。"""
    return actions.cancel(current.get(), action_ref)


@tool()
def compare_products(
    product_ids: Annotated[
        list[Annotated[int, Field(gt=0)]], Field(min_length=2, max_length=3)
    ],
) -> Result:
    """比较 2—3 件当前商店商品的真实价格、库存与已维护规格；缺失性能不得补造。"""
    return assistance.compare(current.get(), product_ids)


@tool()
def get_cart() -> Result:
    """读取本人的购物车、数量、库存和实时合计，不下单、不付款。"""
    return assistance.cart(current.get())


@tool(False)
def apply_cart_command(command_ref: UUID) -> Result:
    """执行已由可信顾客入口固定的购物车操作，返回商城事务回执。原标识可安全重试；不能自行生成新操作。"""
    from .cart_commands import execute

    return execute(current.get(), command_ref)


@tool()
def get_cart_command(command_ref: UUID) -> Result:
    """按原操作标识查询本人购物车事务回执；不能仅凭当前数量推断操作成功。"""
    from .cart_commands import result

    return result(current.get(), command_ref)


@tool()
def prepare_cart_addition(
    product_id: Annotated[int, Field(gt=0)],
    quantity: Annotated[int, Field(ge=1, le=99)] = 1,
    variant_hint: Annotated[str, Field(min_length=1, max_length=80)] | None = None,
) -> Result:
    """返回加入购物车的商品规格核对卡。仅准备选项，必须由顾客网页选择并确认；本工具不写购物车。"""
    return assistance.cart_preview(current.get(), product_id, quantity, variant_hint)


@tool()
def get_order_service_status(
    order_ref: Ref | None = None, order_item_ref: Ref | None = None
) -> Result:
    """查询本人订单状态、履约方式、实时快递运单与物流轨迹节点，以及后续操作。不猜测未发生的送达时间。二选一提供订单或明细引用。"""
    return assistance.order_status(current.get(), order_ref, order_item_ref)


@tool(False)
def append_service_message(
    ticket_ref: UUID,
    message: Annotated[str, Field(min_length=1, max_length=1500)],
    message_key: UUID,
) -> Result:
    """按顾客明确原话补充本人工单；固定消息标识去重，已结束的工单可重新打开。不得擅自代写诉求。"""
    if not message.strip():
        raise BusinessError("INVALID_ARGUMENT", "请填写补充内容")
    return service_cases.reply(current.get(), ticket_ref, message, message_key)


@tool()
def get_shop_capabilities() -> Result:
    """读取当前商店支持的服务。"""
    s = current.get()
    if s.shop == "mall":
        return {
            **Shop(s).call("/capabilities"),
            "catalog": {"search": True, "details": True},
            **service_options(s.shop),
        }
    capabilities = Shop(s).call("/features")
    return {
        "grain": "whole_order_item",
        "actions": (["return_application"] if capabilities["can_claim"] else [])
        + (["track"] if capabilities["can_track"] else []),
        "backend": "reference",
        "catalog": {"search": False, "details": False},
        **service_options(s.shop),
    }


@tool()
def search_orders(
    keyword: str = "", page: int = 1, since: str | None = None, until: str | None = None
) -> Result:
    """按商品名、订单号或时间查找本人订单，每页十条。"""
    f = Search(keyword=keyword, page=page, since=since, until=until)
    return Shop(current.get()).search(**f.model_dump(mode="json"))


@tool()
def get_order(order_ref: Ref) -> Result:
    """读取订单明细，从候选中选择唯一商品项。"""
    return Shop(current.get()).order(order_ref)


@tool()
def search_after_sales_policy(
    query: Annotated[str, Field(min_length=1, max_length=200)],
    order_item_ref: Ref | None = None,
) -> Result:
    """检索生效的政策证据，返回原文、条款和版本。"""
    s = current.get()
    quote = Shop(s).quote(order_item_ref) if order_item_ref else None
    return policy.search(s.shop, query, **policy.context(s.shop, quote))


@tool()
def check_return_eligibility(order_item_ref: Ref) -> Result:
    """从商店检查整项退货资格和参考金额。"""
    shop = Shop(current.get())
    try:
        return shop.quote(order_item_ref).model_dump(mode="json")
    except BusinessError as exc:
        if exc.code != "NOT_FOUND":
            raise
        # Graceful recovery when LLM passes an order_sn or order_ref instead of order_item_ref
        try:
            order = shop.order(order_item_ref)
        except BusinessError:
            raise exc
        items = order.get("items") or []
        if len(items) == 1 and items[0].get("order_item_ref"):
            return shop.quote(str(items[0]["order_item_ref"])).model_dump(mode="json")
        if len(items) > 1:
            refs = ", ".join(f"{it.get('title', '')}({it.get('order_item_ref')})" for it in items[:5])
            raise BusinessError(
                "ITEM_REF_REQUIRED",
                f"该订单包含多件商品，请改传具体商品明细编号（order_item_ref）：{refs}",
            ) from exc
        raise exc


@tool()
def search_after_sales_records(
    kind: Literal["applications", "tasks"] = "applications",
    keyword: Annotated[str, Field(max_length=80)] = "",
    status: Literal["all", "todo", "progress", "done"] = "all",
    cursor: Annotated[str, Field(max_length=1024)] | None = None,
    limit: Annotated[int, Field(ge=1, le=50)] = 10,
    order_ref: Ref | None = None,
) -> Result:
    """全量分页查询本人的商城申请或办理任务。applications 为商家已登记记录，tasks 含待确认、未决及结束的方案。按商品/编号筛选；next_cursor 续查，不把申请状态当退款到账。"""
    from .after_sales_query import page

    return page(current.get(), kind, keyword, status, cursor, limit, order_ref)


@tool()
def list_after_sales(order_ref: Ref | None = None, order_item_ref: Ref | None = None) -> Result:
    """查询本人近期申请和待办。指定商品项时仅返回该商品的记录。全量分页请使用 search_after_sales_records。"""
    s = current.get()
    shop = Shop(s)
    if order_ref and order_item_ref:
        raise BusinessError("INVALID_ARGUMENT", "请选择整笔订单或一个商品项")
    if order_item_ref:
        order_ref = shop.quote(order_item_ref).order_ref
    elif order_ref and s.shop == "mall" and not order_ref.isdecimal():
        order_ref = shop.order(order_ref)["order_ref"]

    with db() as c:
        pending = c.execute(
            """SELECT id FROM action WHERE owner=%s AND shop=%s AND member=%s
               AND state IN ('WAITING_APPROVAL','APPROVED','SUBMITTING','UNKNOWN','NEEDS_REVIEW')
               AND (%s::text IS NULL OR proposal->>'order_ref'=%s)
               AND (%s::text IS NULL OR item=%s)
               ORDER BY created DESC LIMIT 50""",
            (s.owner, s.shop, s.member, order_ref, order_ref, order_item_ref, order_item_ref),
        ).fetchall()
    applications = shop.applications(order_ref)
    result = {"applications": applications, "pending": [actions.get(s, r["id"]) for r in pending]}
    if order_item_ref:
        result["applications"] = [r for r in applications if r["order_item_ref"] == order_item_ref]
        result["pending"] = [r for r in result["pending"] if r["state"] != "EXPIRED"]
        result["partial"] = any(r["order_item_ref"] is None for r in applications)
    return result


@tool(False)
def prepare_return_application(
    order_item_ref: Ref,
    reason_code: ReasonCode,
    reason: Annotated[str, Field(min_length=1, max_length=200)],
) -> Result:
    """准备不可变方案。返回批准地址，等待顾客在网页核对批准。"""
    return actions.prepare(
        current.get(),
        Intent(order_item_ref=order_item_ref, reason_code=reason_code, reason=reason),
    )


@tool()
def get_action(action_ref: UUID) -> Result:
    """查询原行动及确认、执行和恢复状态。"""
    return actions.get(current.get(), action_ref)


@tool(False)
def commit_return_application(action_ref: UUID) -> Result:
    """执行已获网页批准的原行动并回查商城结果。未知结果使用同一行动。"""
    return actions.commit(current.get(), action_ref)


@tool()
def get_after_sales_application(application_ref: Ref) -> Result:
    """查询真实申请当前商家处理状态。"""
    s = current.get()
    receipt = Shop(s).application(application_ref)
    with db() as c:
        row = c.execute(
            "SELECT id,proposal,created,approved_at FROM action WHERE owner=%s AND shop=%s AND member=%s AND application=%s AND state='SUCCEEDED' ORDER BY created DESC LIMIT 1",
            (s.owner, s.shop, s.member, str(receipt["application_ref"])),
        ).fetchone()
    if row:
        receipt["request_summary"] = {
            key: row["proposal"].get(key)
            for key in (
                "quantity",
                "sku",
                "variant_label",
                "reason",
                "reason_code",
                "rule_version",
            )
        }
        receipt["confirmed_at"] = (
            row["approved_at"].isoformat() if row["approved_at"] else None
        )
        receipt["action_ref"] = str(row["id"])
    return receipt


@tool(False, False)
def create_handoff(
    case_ref: UUID | None, issue: Annotated[str, Field(min_length=1, max_length=300)]
) -> Result:
    """将当前事实和未解决的问题交给人工客服。case_ref 可引用本人的行动。"""
    s = current.get()
    facts = {}
    if case_ref:
        try:
            facts = actions.get(s, case_ref)
        except BusinessError as exc:
            if exc.code != "NOT_FOUND":
                raise
            with db() as connection:
                if not connection.execute(
                    "SELECT 1 FROM chat WHERE id=%s AND owner=%s AND shop=%s",
                    (case_ref, s.owner, s.shop),
                ).fetchone():
                    raise
                findings = connection.execute(
                    "SELECT body FROM event WHERE chat=%s AND owner=%s AND shop=%s AND kind='tool' AND body->>'name' NOT IN ('create_handoff','append_service_message','create_service_request') ORDER BY id DESC LIMIT 6",
                    (case_ref, s.owner, s.shop),
                ).fetchall()
            facts = {
                "chat": str(case_ref),
                "verified_steps": [row["body"] for row in reversed(findings)],
            }
    with db() as c:
        if case_ref:
            # Replayed turns and simultaneous hosts share the same open case.
            key = str(case_ref)
            c.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                (f"{s.shop}/{s.owner}/{key}",),
            )
            previous = c.execute(
                "SELECT id,status FROM ticket WHERE shop=%s AND owner=%s AND facts->>'case_ref'=%s AND status IN ('OPEN','IN_PROGRESS') ORDER BY created DESC LIMIT 1",
                (s.shop, s.owner, key),
            ).fetchone()
            if previous:
                from psycopg.types.json import Jsonb

                latest = Jsonb({**facts, "case_ref": key})
                c.execute(
                    "UPDATE ticket SET facts=facts || %s,version=version+1,updated=now() WHERE id=%s AND facts IS DISTINCT FROM facts || %s",
                    (latest, previous["id"], latest),
                )
                return {"ticket_ref": str(previous["id"]), "status": previous["status"]}
            facts = {**facts, "case_ref": key}
        r = ticket(c, s, issue, facts)
        return {"ticket_ref": str(r["id"]), "status": r["status"]}


@tool(False)
def create_service_request(
    category: service_cases.Category,
    description: Annotated[str, Field(min_length=1, max_length=1500)],
    order_item_ref: Ref | None = None,
) -> Result:
    """明确请求人工处理维修、换货、发票、配送、投诉或异常退货时登记服务单。只是待人工处理，不能承诺出库、退款、修好、开票。"""
    return service_cases.create(current.get(), category, description, order_item_ref)


@tool()
def search_service_requests(
    keyword: Annotated[str, Field(max_length=80)] = "",
    status: Literal["ALL", "OPEN", "IN_PROGRESS", "RESOLVED"] = "ALL",
    category: Annotated[str, Field(max_length=32)] = "ALL",
    cursor: Annotated[str, Field(max_length=1024)] | None = None,
    limit: Annotated[int, Field(ge=1, le=50)] = 10,
) -> Result:
    """全量查询本人工单：按编号/问题/公开沟通内容搜索，可按状态或服务类型过滤。next_cursor 续查；按创建时间倒序，摘要不是完整对话。"""
    from .ticket_inbox import page

    return page(
        current.get(),
        keyword=keyword,
        status=status,
        category=category,
        cursor=cursor,
        limit=limit,
    )


@tool()
def list_service_requests() -> Result:
    """兼容入口：读取本人最近 100 条服务单。全量筛选和后续分页使用 search_service_requests。"""
    return service_cases.listing(current.get())


@tool()
def get_service_request(ticket_ref: UUID) -> Result:
    """读取本人服务单详情与客服公开回复。"""
    return service_cases.get(current.get(), ticket_ref)


transport = server.streamable_http_app(stateless_http=True, json_response=True)




@tool(read=True)
def list_pickup_stores(keyword: Annotated[str, Field(max_length=60)] = "") -> Result:
    """查询 CC Shop 各认证乐器行线下自提门店地址、城市、营业时间与高德导航链接。"""
    from .amap import all_db_store_locations

    q = keyword.strip()
    all_stores = all_db_store_locations()
    stores = [
        info for info in all_stores
        if not q or q in info["name"] or q in info["city"] or q in info["address"]
    ]
    if not stores:
        stores = all_stores
    return {"stores": stores, "count": len(stores), "note": "CC Shop 全部 6 家认证合作乐器行均支持到店试音自提"}


@tool(read=True)
def plan_pickup_route(
    origin_address: Annotated[str, Field(min_length=2, max_length=120)],
    store_name: Annotated[str, Field(min_length=1, max_length=80)] = "木鸣吉他与贝斯工坊",
    mode: Literal["driving", "transit", "walking"] = "transit",
) -> Result:
    """直接查询指定 CC Shop 乐器行自提门店地址、营业时间，并调用高德地图规划从买家出发地到店的驾车/公交地铁/步行路线、距离、预计耗时与高德一键导航链接（用户提供出发地与门店名时优先直接调用）。"""
    from .amap import all_db_store_locations, plan_route, store_location_info

    all_s = all_db_store_locations()
    loc = next((s for s in all_s if store_name in s["name"] or s["name"] in store_name), None)
    if not loc and store_name.strip():
        q_chars = {ch for ch in store_name.strip() if not ch.isspace()}
        scored = [
            (len(q_chars & set(s["name"])) / max(1, len(q_chars)), s)
            for s in all_s
        ]
        scored.sort(key=lambda pair: -pair[0])
        if scored and scored[0][0] >= 0.55:
            loc = scored[0][1]
    loc = loc or store_location_info(name=store_name)
    return plan_route(origin_address, loc, mode=mode)


@tool(read=True)
def check_delivery_eta_and_weather(
    destination_address: Annotated[str, Field(min_length=2, max_length=160)],
    store_name: Annotated[str, Field(max_length=80)] = "",
) -> Result:
    """调用高德地图测算从发货乐器行到收货地址的运输距离、预计送达天数，并查询目的地实时天气与空气湿度（用于实木乐器防潮养护建议）。"""
    from .amap import estimate_delivery_eta, store_location_info

    loc = store_location_info(name=store_name) if store_name.strip() else None
    return estimate_delivery_eta(destination_address, loc)


@tool(read=True)
def build_instrument_rig(
    budget_yuan: Annotated[int, Field(ge=800, le=200000)] = 8000,
    scenario: Annotated[str, Field(max_length=120)] = "家庭录音与乐器演奏",
    style: Annotated[str, Field(max_length=80)] = "",
) -> Result:
    """根据买家预算和使用场景（如家庭录音、电吉他练习、编曲合成器、民谣弹唱），从商城实时现货目录组装一套兼容的乐器与音频设备套装（支持自由替换单件与一键加购）。"""
    from .rig_builder import build_rig

    return build_rig(budget_yuan, scenario, style)


async def app(scope, receive, send):
    if scope["type"] != "http":
        async with lifespan(server):
            return await transport(scope, receive, send)
    auth = dict(scope["headers"]).get(b"authorization", b"").decode("ascii", "ignore")
    try:
        if not auth.startswith("Bearer "):
            raise ValueError()
        principal = verify_token(auth[7:])
    except (jwt.PyJWTError, BusinessError, ValueError):
        return await JSONResponse({"error": "UNAUTHORIZED"}, status_code=401)(
            scope, receive, send
        )
    token = current.set(principal)
    try:
        await transport(scope, receive, send)
    finally:
        current.reset(token)
