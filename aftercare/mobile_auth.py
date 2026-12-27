"""App & Desktop Bearer JWT authentication, version check, and self-service account deletion."""

import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

import jwt
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import Field

from . import auth
from .config import required
from .contracts import StrictModel
from .db import db, digest
from .rate_limit import enforce_rate_limit

router = APIRouter(prefix="/api/v1", tags=["mobile-app"])

ACCESS_TTL_SECONDS = 3600
REFRESH_TTL_DAYS = 30
MOBILE_AUDIENCE = "aftercare-mobile"

PROTECTED_ACCOUNTS = {
    "operator",
    "unbound",
    "demo1",
    "demo2",
    "demo3",
    "demo4",
    "demo5",
    "demo6",
    "cc_guitar_atelier",
    "cc_synth_studio",
    "cc_pro_audio",
    "cc_orchestra_care",
    "cc_drum_percussion",
    "cc_gear_supply",
}


def issue_access_token(owner: str, shop: str, role: str) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "aud": MOBILE_AUDIENCE,
            "sub": owner,
            "shop": shop,
            "role": role,
            "iat": now,
            "exp": now + timedelta(seconds=ACCESS_TTL_SECONDS),
        },
        required("TOOL_TOKEN_SECRET"),
        algorithm="HS256",
    )


def verify_access_token(raw: str) -> dict:
    try:
        data = jwt.decode(
            raw,
            required("TOOL_TOKEN_SECRET"),
            audience=MOBILE_AUDIENCE,
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "shop", "role"]},
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(401, "访问令牌无效或已过期，请重新登录") from exc
    return {
        "owner": str(data["sub"]),
        "shop": str(data["shop"]),
        "role": str(data["role"]),
    }


def _create_refresh_token(connection, owner: str, shop: str, device_name: str) -> str:
    raw = secrets.token_urlsafe(36)
    connection.execute(
        """INSERT INTO mobile_refresh_token (digest, owner, shop, device_name, expires)
           VALUES (%s, %s, %s, %s, now() + make_interval(days => %s))""",
        (digest(raw), owner, shop, (device_name or "")[:80], REFRESH_TTL_DAYS),
    )
    return raw


class TokenLogin(StrictModel):
    name: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)
    shop: Literal["mall", "reference"] = "mall"
    device_name: str = Field(default="", max_length=80)


class TokenRefresh(StrictModel):
    refresh_token: str = Field(min_length=16, max_length=256)
    device_name: str = Field(default="", max_length=80)


class TokenRevoke(StrictModel):
    refresh_token: str = Field(min_length=16, max_length=256)


class AccountDeleteRequest(StrictModel):
    password: str = Field(min_length=1, max_length=256)


@router.get("/app/version")
def app_version():
    return {
        "app": "CC Shop",
        "latest_version": "1.0.0",
        "min_supported_version": "1.0.0",
        "force_update": False,
        "platforms": {
            "ios": "1.0.0",
            "android": "1.0.0",
            "desktop": "1.0.0",
        },
        "release_notes": "CC Shop 1.0：支持器乐商城浏览、认证琴行、自提/快递物流追踪与智能客服。",
    }


@router.post("/auth/token")
def issue_mobile_token(data: TokenLogin, request: Request):
    enforce_rate_limit(
        request,
        "mobile_auth_login",
        20,
        detail="登录尝试过于频繁，请 1 分钟后再试",
        exempt_direct_local=True,
    )
    with db() as c:
        acct = c.execute(
            "SELECT name, password, role, active FROM account WHERE name=%s AND active",
            (data.name.strip(),),
        ).fetchone()
        try:
            auth.hasher.verify(acct["password"] if acct else auth.DUMMY, data.password)
        except VerificationError as exc:
            raise HTTPException(401, "账号或密码不正确") from exc
        if not acct:
            raise HTTPException(401, "账号或密码不正确")
        refresh = _create_refresh_token(c, acct["name"], data.shop, data.device_name)

    access = issue_access_token(acct["name"], data.shop, acct["role"])
    return {
        "token_type": "Bearer",
        "access_token": access,
        "refresh_token": refresh,
        "expires_in": ACCESS_TTL_SECONDS,
        "user": {
            "name": acct["name"],
            "role": acct["role"],
            "shop": data.shop,
        },
    }


@router.post("/auth/refresh")
def refresh_mobile_token(data: TokenRefresh, request: Request):
    enforce_rate_limit(
        request,
        "mobile_auth_refresh",
        30,
        detail="令牌刷新过于频繁，请稍后再试",
        exempt_direct_local=True,
    )
    tok_digest = digest(data.refresh_token)
    with db() as c:
        row = c.execute(
            """SELECT r.owner, r.shop, r.device_name, a.role
               FROM mobile_refresh_token r
               JOIN account a ON a.name = r.owner
               WHERE r.digest = %s AND NOT r.revoked AND r.expires > now() AND a.active
               FOR UPDATE OF r""",
            (tok_digest,),
        ).fetchone()
        if not row:
            raise HTTPException(401, "刷新令牌已失效，请重新登录")
        c.execute(
            "UPDATE mobile_refresh_token SET revoked = true WHERE digest = %s",
            (tok_digest,),
        )
        next_refresh = _create_refresh_token(
            c, row["owner"], row["shop"], data.device_name or row["device_name"]
        )

    access = issue_access_token(row["owner"], row["shop"], row["role"])
    return {
        "token_type": "Bearer",
        "access_token": access,
        "refresh_token": next_refresh,
        "expires_in": ACCESS_TTL_SECONDS,
        "user": {
            "name": row["owner"],
            "role": row["role"],
            "shop": row["shop"],
        },
    }


@router.post("/auth/revoke")
def revoke_mobile_token(data: TokenRevoke):
    with db() as c:
        c.execute(
            "UPDATE mobile_refresh_token SET revoked = true WHERE digest = %s",
            (digest(data.refresh_token),),
        )
    return {"ok": True}


@router.delete("/account")
def delete_own_account(
    data: AccountDeleteRequest,
    response: Response,
    user: Annotated[dict, Depends(auth.session)],
):
    owner = user["owner"]
    if user["role"] != "customer" or owner in PROTECTED_ACCOUNTS or owner.startswith("cc_"):
        raise HTTPException(403, "演示及商家内置账号不支持自助注销")
    with db() as c:
        acct = c.execute(
            "SELECT name, password, active FROM account WHERE name=%s AND active",
            (owner,),
        ).fetchone()
        if not acct:
            raise HTTPException(404, "账号不存在")
        try:
            auth.hasher.verify(acct["password"], data.password)
        except VerificationError as exc:
            raise HTTPException(401, "密码验证失败，无法注销账号") from exc
        c.execute("UPDATE account SET active = false WHERE name = %s", (owner,))
        c.execute("DELETE FROM session WHERE owner = %s", (owner,))
        c.execute(
            "UPDATE mobile_refresh_token SET revoked = true WHERE owner = %s",
            (owner,),
        )
    response.delete_cookie("aftercare")
    return {"ok": True, "deleted": owner}
