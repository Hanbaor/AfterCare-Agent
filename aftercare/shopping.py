"""Customer shopping endpoints for the local mall storefront."""

from uuid import UUID, uuid4
import os
import secrets

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import Field

from . import auth
from .config import required
from .contracts import StrictModel
from .db import db, scope

router = APIRouter(prefix="/api/shopping")


def shopper(user=Depends(auth.session)):
    if user["role"] != "customer" or user["shop"] != "mall":
        raise HTTPException(403, "购物袋仅供拾物商城会员使用")
    return scope(user["owner"], user["shop"])


def merchant(path, *, member=None, body=None):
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


@router.get("/cart")
def cart(s=Depends(shopper)):
    return merchant("cart", member=s.member)


@router.post("/cart")
def change_cart(change: Change, s=Depends(shopper)):
    return merchant("cart", member=s.member, body=change.model_dump())


@router.post("/checkout")
def checkout(intent: Checkout, s=Depends(shopper)):
    return merchant("checkout", member=s.member, body=intent.model_dump(mode="json"))


@router.post("/pickup/{order}")
def pickup(order: int, s=Depends(shopper)):
    return merchant(f"pickup/{order}", member=s.member, body={})


def demo_enabled():
    return os.getenv("LOCAL_SHOP_DEMO") == "1"


@router.get("/experience")
def experience():
    return {"enabled": demo_enabled()}


@router.post("/experience")
def start_experience(request: Request, response: Response):
    if not demo_enabled() or request.url.hostname not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise HTTPException(404)
    if request.headers.get("origin") != os.getenv(
        "PUBLIC_ORIGIN", "http://localhost:8780"
    ):
        raise HTTPException(403, "请在本机商城页面进入体验。")
    visitor = uuid4()
    owner = "visitor-" + visitor.hex
    password = secrets.token_urlsafe(32)
    member = merchant(f"guest/{visitor}", body={})["member"]
    with db() as c:
        c.execute(
            "INSERT INTO account VALUES (%s,%s,'customer',true)",
            (owner, auth.hasher.hash(password)),
        )
        c.execute("INSERT INTO binding VALUES (%s,'mall',%s)", (owner, member))
    response.set_cookie(
        "aftercare",
        auth.login(owner, password, "mall"),
        httponly=True,
        samesite="strict",
        max_age=28800,
    )
    return {"ok": True}
