"""Customer shopping endpoints for the local mall storefront."""

from uuid import UUID, uuid4
from typing import Literal, Annotated
import hmac
import os
import secrets

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response, Query
from psycopg import Error as DatabaseError
from pydantic import Field, field_validator

from . import auth
from .config import required
from .contracts import StrictModel
from .db import db, scope
from .merchants import LoginName, merchant_backend
from .product_images import cover_images
from .storefront import sellers
from .time_format import utc_text

router = APIRouter(prefix="/api/shopping")


def shopper(user=Depends(auth.session)):
    if user["role"] != "customer" or user["shop"] != "mall":
        raise HTTPException(403, "购物袋仅供 CC Shop 会员使用")
    return scope(user["owner"], user["shop"])


def merchant(path, *, member=None, body=None, params=None):
    headers = {"X-Shop-Key": required("SHOPPING_KEY")}
    if member:
        headers["X-Member"] = member
    try:
        with httpx.Client(trust_env=False, timeout=10) as client:
            response = client.request(
                "GET" if body is None else "POST",
                "http://127.0.0.1:18785/agent-bridge/v1/shop/" + path,
                headers=headers,
                json=body,
                params=params,
            )
        if response.status_code == 409:
            raise HTTPException(409, "商品、库存或购物袋已变化，请刷新后重新核对。")
        if response.status_code == 404:
            raise HTTPException(404, "没有找到该商品或本人的订单。")
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(503, "商城暂时未返回结果，请稍后重试。") from exc


class Change(StrictModel):
    sku: str = Field(pattern=r"^[A-Za-z0-9-]{1,64}$")
    previous: int = Field(ge=0, le=99)
    quantity: int = Field(ge=0, le=99)


class Checkout(StrictModel):
    operation: UUID
    version: UUID
    skus: list[Annotated[str, Field(pattern=r"^[A-Za-z0-9-]{1,64}$")]] | None = Field(
        default=None, min_length=1, max_length=100
    )

    @field_validator("skus")
    @classmethod
    def unique_skus(cls, value):
        if value is not None and len(value) != len(set(value)):
            raise ValueError("商品规格不能重复选择")
        return value


class BuyNow(StrictModel):
    operation: UUID
    version: UUID
    sku: str = Field(pattern=r"^[A-Za-z0-9-]{1,64}$")
    quantity: int = Field(ge=1, le=99)


def seller_basket(result):
    """Add display-only catalog data without changing the mall's checkout version."""
    product_ids = list({line["product_id"] for line in result["lines"]})
    try:
        merchants = sellers(product_ids)
        images = cover_images(product_ids)
    except (HTTPException, DatabaseError):
        return {**result, "seller_details_unavailable": True}
    return {
        **result,
        "lines": [
            {**line, "seller": merchants.get(line["product_id"]), "image_url": images.get(line["product_id"])}
            for line in result["lines"]
        ],
    }


@router.get("/preview")
def preview(
    sku: str = Query(pattern=r"^[A-Za-z0-9-]{1,64}$"),
    quantity: int = Query(ge=1, le=99),
    s=Depends(shopper),
    with_sellers: bool = False,
):
    result = merchant(
        "preview", member=s.member, params={"sku": sku, "quantity": quantity}
    )
    return seller_basket(result) if with_sellers else result


@router.post("/buy-now")
def buy_now(intent: BuyNow, s=Depends(shopper)):
    return merchant("buy-now", member=s.member, body=intent.model_dump(mode="json"))


@router.get("/cart")
def cart(s=Depends(shopper), with_sellers: bool = False):
    result = merchant("cart", member=s.member)
    return seller_basket(result) if with_sellers else result


@router.post("/cart")
def change_cart(change: Change, s=Depends(shopper), with_sellers: bool = False):
    result = merchant("cart", member=s.member, body=change.model_dump())
    return seller_basket(result) if with_sellers else result


@router.post("/checkout")
def checkout(intent: Checkout, s=Depends(shopper)):
    return merchant("checkout", member=s.member, body=intent.model_dump(mode="json"))


@router.get("/operations/{operation}")
def shopping_operation(operation: UUID, s=Depends(shopper)):
    return merchant("operations/" + str(operation), member=s.member)


@router.post("/pickup/{order}")
def pickup(order: int, s=Depends(shopper)):
    if not 0 < order <= 9223372036854775807:
        raise HTTPException(404, "没有找到本人的订单")
    preparation = pickup_summary(s.member, [str(order)]).get(str(order))
    if preparation and not preparation["pickup_ready"]:
        raise HTTPException(409, "这笔订单还有乐器行在调校备货或发货，请等齐后再确认")
    if preparation and preparation.get("fulfillment_mode") == "shipping":
        return {"status": merchant_backend("buyer", "confirm_receipt", {"member": s.member, "id": order})["receipt_status"]}
    return merchant(f"pickup/{order}", member=s.member, body={})


def pickup_summary(member, refs):
    return merchant_backend("buyer", "buyer_orders", {"member": member, "refs": refs}) if refs else {}


@router.get("/orders/{ref}")
def order_details(ref: int, s=Depends(shopper)):
    if not 0 < ref <= 9223372036854775807:
        raise HTTPException(404, "没有找到本人的订单")
    return merchant_backend("buyer", "buyer_order", {"member": s.member, "id": ref})


class BuyerRegistration(StrictModel):
    name: LoginName
    password: str = Field(min_length=12, max_length=128)


def register_buyer(name, password, request, response):
    # A retry after a bridge timeout must locate the same mall member.
    member_key = UUID(bytes=hmac.digest(
        required("SHOPPING_KEY").encode(), ("buyer/" + name).encode(), "sha256"
    )[:16])
    password_hash = auth.hasher.hash(password)
    with db() as connection:
        auth.register_account(connection, name, password_hash, "customer")
        member = merchant(f"guest/{member_key}", body={})["member"]
        connection.execute("INSERT INTO binding VALUES (%s,'mall',%s)", (name, member))
        token = auth.create_session(connection, name, "mall", request.cookies.get("aftercare"))
    auth.set_session_cookie(response, token)
    return {"ok": True}


@router.post("/register", status_code=201)
def register(data: BuyerRegistration, request: Request, response: Response):
    from .rate_limit import enforce_rate_limit
    enforce_rate_limit(request, "auth_register", 8, detail="注册请求过于频繁，请稍后再试", exempt_direct_local=True)
    from .doctor import active

    if active() != "mall":
        raise HTTPException(404, "当前商店暂未开放注册")
    if request.headers.get("origin") != os.getenv("PUBLIC_ORIGIN", "http://localhost:8780"):
        raise HTTPException(403, "请从商城页面注册")
    return register_buyer(data.name, data.password, request, response)


def demo_enabled(request):
    return os.getenv("LOCAL_SHOP_DEMO") == "1" and request.url.hostname in {
        "localhost", "127.0.0.1", "::1",
    }


@router.get("/experience")
def experience(request: Request):
    return {"enabled": demo_enabled(request)}


@router.post("/experience")
def start_experience(request: Request, response: Response):
    if not demo_enabled(request):
        raise HTTPException(404)
    if request.headers.get("origin") != os.getenv(
        "PUBLIC_ORIGIN", "http://localhost:8780"
    ):
        raise HTTPException(403, "请在本机商城页面进入体验。")
    return register_buyer("visitor-" + uuid4().hex, secrets.token_urlsafe(32), request, response)


@router.get("/orders")
def orders(
    keyword: str = Query(default="", max_length=80),
    page: int = Query(default=1, ge=1, le=1000),
    state: Literal["all", "pickup", "completed"] = "all",
    s=Depends(shopper),
):
    result = merchant(
        "orders",
        member=s.member,
        params={"keyword": keyword, "page": page, "state": state},
    )
    states = ["待付款", "待发货", "已发货", "已完成", "已关闭", "无效"]
    pickup_orders = [row["order_ref"] for row in result["items"]
                     if row["raw_status"] == 2 and row["order_sn"].startswith("SW")]
    preparation = pickup_summary(s.member, pickup_orders)
    for row in result["items"]:
        row["create_time"] = utc_text(row.get("create_time"))
        status = row["raw_status"]
        prep = preparation.get(row["order_ref"], {})
        is_ship = prep.get("fulfillment_mode") == "shipping"
        row["fulfillment_mode"] = "shipping" if is_ship else "pickup"
        row["status"] = (
            (
                ("已发货 · 待签收" if prep.get("pickup_ready", True) else "待发货")
                if is_ship
                else ("待自提" if prep.get("pickup_ready", True) else "备货中")
            )
            if status == 2 and row["order_sn"].startswith("SW")
            else (
                states[status]
                if isinstance(status, int) and 0 <= status < len(states)
                else "待核实"
            )
        )
    return result


class CartCommand(Change):
    operation: UUID
    source_event: int = Field(gt=0)


@router.post("/cart-commands")
def cart_command(command: CartCommand, s=Depends(shopper)):
    from . import cart_commands

    payload = {
        **command.model_dump(exclude={"operation", "source_event"}),
        "mode": "set",
        "version": None,
    }
    operation = cart_commands.prepare(
        s, command.operation, payload, source_event=command.source_event
    )
    return {"operation": str(operation), **cart_commands.execute(s, operation)}


@router.get("/cart-commands/event/{event}")
def cart_event(event: int, s=Depends(shopper)):
    from .cart_commands import by_event

    return by_event(s, event)


class FulfillmentUpdate(StrictModel):
    mode: Literal["pickup", "shipping"]
    shipping_method: Literal["pickup", "standard_express", "pro_wooden_crate"] = "standard_express"
    receiver_name: str = Field(default="", max_length=64)
    receiver_phone: str = Field(default="", max_length=32)
    receiver_address: str = Field(default="", max_length=240)
    note: str = Field(default="", max_length=300)


@router.post("/orders/{ref}/fulfillment")
def update_order_fulfillment(ref: int, body: FulfillmentUpdate, s=Depends(shopper)):
    if not 0 < ref <= 9223372036854775807:
        raise HTTPException(404, "没有找到本人的订单")
    if body.mode == "shipping" and (
        not body.receiver_name.strip()
        or not body.receiver_phone.strip()
        or not body.receiver_address.strip()
    ):
        raise HTTPException(422, "选择防震专递配送时请完整填写收件人、联系电话和收货地址")
    return merchant_backend(
        "buyer",
        "set_fulfillment",
        {"member": s.member, "id": ref, **body.model_dump()},
    )
