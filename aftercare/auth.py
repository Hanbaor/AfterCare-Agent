import os
import secrets
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import HTTPException, Request, Response
from .db import db, digest, scope
from .config import required

hasher = PasswordHasher()
DUMMY = hasher.hash(secrets.token_urlsafe(24))


def register_account(connection, name, password_hash, role):
    if name in {"operator", "unbound", *(f"demo{i}" for i in range(1, 7))}:
        raise HTTPException(409, "该账号已被使用")
    account = connection.execute(
        "INSERT INTO account(name,password,role) VALUES (%s,%s,%s) "
        "ON CONFLICT (name) DO NOTHING RETURNING name",
        (name, password_hash, role),
    ).fetchone()
    if not account:
        raise HTTPException(409, "该账号已被使用")


def create_session(connection, name, shop, previous):
    if previous:
        connection.execute("DELETE FROM session WHERE digest=%s", (digest(previous),))
    token = secrets.token_urlsafe(32)
    connection.execute(
        "INSERT INTO session VALUES(%s,%s,%s,%s,now()+interval '8 hours')",
        (digest(token), name, shop, secrets.token_urlsafe(24)),
    )
    return token


def set_session_cookie(response: Response, token: str):
    response.set_cookie(
        "aftercare", token, httponly=True, samesite="strict", max_age=28800,
        secure=os.getenv("PUBLIC_ORIGIN", "").startswith("https://"),
    )


def login(name, password, shop, previous=None):
    with db() as c:
        a = c.execute(
            "SELECT * FROM account WHERE name=%s AND active", (name,)
        ).fetchone()
        try:
            hasher.verify(a["password"] if a else DUMMY, password)
        except VerificationError:
            raise HTTPException(401, "账号或密码不正确")
        if not a:
            raise HTTPException(401, "账号或密码不正确")
        return create_session(c, name, shop, previous)


def session(request: Request):
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        from .mobile_auth import verify_access_token

        claims = verify_access_token(auth_header[7:].strip())
        with db() as c:
            acct = c.execute(
                "SELECT name, role FROM account WHERE name=%s AND active",
                (claims["owner"],),
            ).fetchone()
        if not acct:
            raise HTTPException(401, "账号已停用或不存在")
        row = {
            "owner": acct["name"],
            "shop": claims["shop"],
            "role": acct["role"],
            "csrf": "",
            "auth_mode": "bearer",
        }
        row["context_tag"] = digest(row["owner"] + "/" + row["shop"] + "/bearer")
        request.state.aftercare_context = row["context_tag"]
        return row

    with db() as c:
        row = c.execute(
            "SELECT s.owner,s.shop,s.csrf,a.role FROM session s JOIN account a ON a.name=s.owner WHERE digest=%s AND expires>now() AND active",
            (digest(request.cookies.get("aftercare", "")),),
        ).fetchone()
    if not row:
        raise HTTPException(401, "请重新登录")
    row["context_tag"] = digest(row["owner"] + "/" + row["shop"] + "/" + row["csrf"])
    request.state.aftercare_context = row["context_tag"]
    expected = request.headers.get("x-aftercare-context")
    if expected and not secrets.compare_digest(expected, row["context_tag"]):
        raise HTTPException(409, "会话已切换，请重新打开页面")
    if request.method not in ("GET", "HEAD") and not secrets.compare_digest(
        request.headers.get("x-csrf", ""), row["csrf"]
    ):
        raise HTTPException(403, "会话校验失败，请刷新")
    return row


def token(owner, shop, *, agent=False):
    scope(owner, shop)
    return jwt.encode(
        {
            "aud": "aftercare-tools",
            "sub": owner,
            "shop": shop,
            "agent": agent,
            "exp": datetime.now(timezone.utc) + timedelta(minutes=30),
        },
        required("TOOL_TOKEN_SECRET"),
        algorithm="HS256",
    )


def verify_token(raw):
    data = jwt.decode(
        raw,
        required("TOOL_TOKEN_SECRET"),
        audience="aftercare-tools",
        algorithms=["HS256"],
        options={"require": ["exp", "sub", "shop"]},
    )
    return replace(scope(data["sub"], data["shop"]), agent=data.get("agent") is not False)
