"""Bounded private images; no public static uploads and no automatic visual judgments."""

import hashlib
import re
from typing import Annotated
from urllib.parse import unquote
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from . import auth, service_cases
from .contracts import BusinessError
from .db import db, emit, scope
from .image_uploads import read_image

router = APIRouter()
CurrentUser = Annotated[dict, Depends(auth.session)]


def metadata(c, ticket):
    rows = c.execute(
        "SELECT id,name,mime,width,height,size,sha256,created FROM ticket_media WHERE ticket=%s ORDER BY created,id",
        (ticket,),
    ).fetchall()
    return [{**r, "url": f"/api/tickets/{ticket}/attachments/{r['id']}"} for r in rows]


def customer(user):
    if user["role"] != "customer":
        raise HTTPException(403, "图片由顾客在本人的服务记录中上传")
    return scope(user["owner"], user["shop"])


@router.post("/api/tickets/{ticket}/attachments")
async def upload(ticket: UUID, req: Request, user: CurrentUser):
    s = customer(user)
    # Check ownership before reading potentially expensive payloads.
    with db() as c:
        service_cases.detail(c, ticket, s.owner, s.shop)
    body, claimed, (width, height) = await read_image(req)
    name = (
        unquote(req.headers.get("x-file-name", "商品问题图片"))
        .replace("\\", "/")
        .rsplit("/", 1)[-1]
    )
    name = re.sub(r"[\x00-\x1f\x7f]", "", name)[:100] or "商品问题图片"
    checksum = hashlib.sha256(body).hexdigest()
    with db() as c:
        c.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
            (f"media/{s.owner}/{s.shop}",),
        )
        service_cases.detail(c, ticket, s.owner, s.shop, True)
        previous = c.execute(
            "SELECT id FROM ticket_media WHERE ticket=%s AND sha256=%s",
            (ticket, checksum),
        ).fetchone()
        if not previous:
            if (
                c.execute(
                    "SELECT count(*) n FROM ticket_media WHERE ticket=%s", (ticket,)
                ).fetchone()["n"]
                >= 5
            ):
                raise BusinessError("MEDIA_LIMIT", "每个服务单最多保留 5 张图片")
            if (
                c.execute(
                    "SELECT count(*) n FROM ticket_media WHERE owner=%s AND shop=%s",
                    (s.owner, s.shop),
                ).fetchone()["n"]
                >= 100
            ):
                raise BusinessError(
                    "MEDIA_QUOTA",
                    "本账号的图片存储已达上限，请整理已有资料或联系管理员",
                )
            c.execute(
                """INSERT INTO ticket_media(id,ticket,owner,shop,name,sha256,mime,width,height,size,content)
                VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (
                    uuid4(),
                    ticket,
                    s.owner,
                    s.shop,
                    name,
                    checksum,
                    claimed,
                    width,
                    height,
                    len(body),
                    body,
                ),
            )
            c.execute(
                "UPDATE ticket SET version=version+1,updated=now(),status=CASE WHEN status='RESOLVED' THEN 'OPEN' ELSE status END WHERE id=%s",
                (ticket,),
            )
            emit(
                c,
                s,
                "service_media",
                {
                    "ticket_ref": str(ticket),
                    "operation": "uploaded",
                    "sha256": checksum,
                },
            )
        return {
            "attachments": metadata(c, ticket),
            "version": service_cases.detail(c, ticket)["version"],
        }


@router.get("/api/tickets/{ticket}/attachments/{ref}")
def download(ticket: UUID, ref: UUID, user: CurrentUser):
    with db() as c:
        if user["role"] == "operator":
            service_cases.detail(c, ticket)
        else:
            s = customer(user)
            service_cases.detail(c, ticket, s.owner, s.shop)
        row = c.execute(
            "SELECT content,mime FROM ticket_media WHERE id=%s AND ticket=%s",
            (ref, ticket),
        ).fetchone()
    if not row:
        raise HTTPException(404, "未找到该图片")
    suffix = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}[
        row["mime"]
    ]
    return Response(
        bytes(row["content"]),
        media_type=row["mime"],
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'inline; filename="attachment-{ref}.{suffix}"',
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )


@router.post("/api/tickets/{ticket}/attachments/{ref}/remove")
def remove(ticket: UUID, ref: UUID, user: CurrentUser):
    s = customer(user)
    with db() as c:
        service_cases.detail(c, ticket, s.owner, s.shop, True)
        row = c.execute(
            "DELETE FROM ticket_media WHERE id=%s AND ticket=%s RETURNING sha256",
            (ref, ticket),
        ).fetchone()
        if row:
            c.execute(
                "UPDATE ticket SET version=version+1,updated=now() WHERE id=%s",
                (ticket,),
            )
            emit(
                c,
                s,
                "service_media",
                {
                    "ticket_ref": str(ticket),
                    "operation": "removed",
                    "sha256": row["sha256"],
                },
            )
        return {
            "attachments": metadata(c, ticket),
            "version": service_cases.detail(c, ticket)["version"],
        }
