"""Merchant-managed storefront galleries."""

import asyncio
import hashlib
import io
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response
from PIL import Image, ImageOps

from .db import db
from .image_uploads import read_image
from .merchants import MerchantUser, merchant_backend, record

router = APIRouter(prefix="/api/merchant/products")
ProductId = Annotated[int, Path(gt=0, le=9223372036854775807)]
MAX_IMAGES = 5
STORE_IMAGE_BYTES = 128 * 1024 * 1024


def owned_product(product_id: ProductId, user: MerchantUser):
    result = merchant_backend(user["owner"], "image_product", {"id": product_id})
    return UUID(result["store_id"])


OwnedStore = Annotated[UUID, Depends(owned_product)]


def web_renditions(picture):
    image = ImageOps.exif_transpose(picture)
    transparent = image.mode in {"RGBA", "LA", "PA"} or "transparency" in image.info
    image = image.convert("RGBA" if transparent else "RGB")
    image.info.clear()
    image.thumbnail((1440, 1440), Image.Resampling.LANCZOS)
    width, height = image.size
    full = io.BytesIO()
    image.save(full, "WEBP", quality=85)
    image.thumbnail((416, 416), Image.Resampling.LANCZOS)
    thumb = io.BytesIO()
    image.save(thumb, "WEBP", quality=80)
    return width, height, full.getvalue(), thumb.getvalue()


def image_link(product_id, row, merchant=False):
    base = "/api/merchant/products" if merchant else "/api/catalog"
    url = f"{base}/{product_id}/images/{row['id']}"
    return {
        "id": str(row["id"]),
        "url": url,
        "thumbnail_url": url + "?thumbnail=true",
        "width": row["width"],
        "height": row["height"],
    }


def cover_images(product_ids):
    if not product_ids:
        return {}
    with db() as connection:
        rows = connection.execute(
            """SELECT DISTINCT ON (i.product_id) i.product_id,i.id,i.width,i.height
               FROM product_image i
               JOIN merchant_store s ON s.id=i.store_id
               JOIN account a ON a.name=s.owner
               WHERE i.product_id=ANY(%s::bigint[]) AND s.status='APPROVED'
                 AND s.shop='mall' AND a.active
               ORDER BY i.product_id, i.featured DESC, i.created, i.id""",
            (product_ids,),
        ).fetchall()
    return {
        row["product_id"]: image_link(row["product_id"], row)["thumbnail_url"]
        for row in rows
    }


def public_gallery(product_id):
    with db() as connection:
        rows = connection.execute(
            """SELECT i.id,i.width,i.height FROM product_image i JOIN merchant_store s ON s.id=i.store_id
               JOIN account a ON a.name=s.owner
               WHERE i.product_id=%s AND s.status='APPROVED' AND s.shop='mall' AND a.active
               ORDER BY i.featured DESC,i.created,i.id LIMIT %s""",
            (product_id, MAX_IMAGES),
        ).fetchall()
    return [image_link(product_id, row) for row in rows]


def private_gallery(connection, store, product_id):
    rows = connection.execute(
        """SELECT id,width,height FROM product_image WHERE store_id=%s AND product_id=%s
           ORDER BY featured DESC,created,id""",
        (store, product_id),
    ).fetchall()
    return {"images": [image_link(product_id, row, merchant=True) for row in rows]}


def lock_store(connection, store):
    # All image writes and quota checks take the same lock.
    if not connection.execute(
        """SELECT s.id FROM merchant_store s JOIN account a ON a.name=s.owner
           WHERE s.id=%s AND s.status='APPROVED' AND s.shop='mall' AND a.active
           FOR UPDATE OF s""",
        (store,),
    ).fetchone():
        raise HTTPException(403, "当前店铺无法维护商品图片")


def save_image(store, product_id, actor, picture):
    width, height, full, thumb = picture
    checksum = hashlib.sha256(full).hexdigest()
    with db() as connection:
        lock_store(connection, store)
        if not connection.execute(
            "SELECT 1 FROM product_image WHERE store_id=%s AND product_id=%s AND sha256=%s",
            (store, product_id, checksum),
        ).fetchone():
            quota = connection.execute(
                """SELECT count(*) FILTER (WHERE product_id=%s) AS images,
                          coalesce(sum(size),0) AS bytes
                   FROM product_image WHERE store_id=%s""",
                (product_id, store),
            ).fetchone()
            if quota["images"] >= MAX_IMAGES:
                raise HTTPException(409, "一个商品最多保留 5 张图片")
            if quota["bytes"] + len(full) + len(thumb) > STORE_IMAGE_BYTES:
                raise HTTPException(409, "店铺图片空间已满，请移除不用的图片")
            row = connection.execute(
                """INSERT INTO product_image(store_id,product_id,sha256,width,height,full_image,thumbnail)
                   VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                (store, product_id, checksum, width, height, full, thumb),
            ).fetchone()
            record(connection, {"id": store}, actor, "PRODUCT_IMAGE_ADDED", {
                "product_id": product_id, "image_id": str(row["id"]),
            })
        return private_gallery(connection, store, product_id)


def content_etag(sha256: str, thumbnail: bool) -> str:
    return f'"{sha256[:24]}{"-thumb" if thumbnail else ""}"'


def image_response(product_id, ref, thumbnail, request, store=None):
    inm = request.headers.get("if-none-match", "") if store is None else ""
    with db() as connection:
        meta = connection.execute(
            """SELECT i.sha256
               FROM product_image i JOIN merchant_store s ON s.id=i.store_id
               JOIN account a ON a.name=s.owner
               WHERE i.product_id=%s AND i.id=%s AND (%s::uuid IS NULL OR i.store_id=%s)
                 AND s.status='APPROVED' AND s.shop='mall' AND a.active""",
            (product_id, ref, store, store),
        ).fetchone()
        if not meta:
            raise HTTPException(404, "商品图片不存在")
        etag = content_etag(meta["sha256"], thumbnail)
        revalidated = store is None and inm == etag
        content = None
        if not revalidated:
            row = connection.execute(
                """SELECT CASE WHEN %s THEN i.thumbnail ELSE i.full_image END AS content
                   FROM product_image i WHERE i.id=%s""",
                (thumbnail, ref),
            ).fetchone()
            content = row["content"] if row else None
    if not revalidated and content is None:
        raise HTTPException(404, "商品图片不存在")
    headers = {"X-Content-Type-Options": "nosniff",
               "Content-Security-Policy": "default-src 'none'; sandbox"}
    if store is None:
        headers.update({"ETag": etag, "Cache-Control": "public, no-cache"})
    if revalidated:
        return Response(status_code=304, headers=headers)
    return Response(content, media_type="image/webp", headers=headers)


@router.get("/{product_id}/images")
def list_images(product_id: ProductId, store: OwnedStore):
    with db() as connection:
        return private_gallery(connection, store, product_id)


@router.post("/{product_id}/images")
async def upload(product_id: ProductId, req: Request, user: MerchantUser, store: OwnedStore):
    _, _, picture = await read_image(req, web_renditions)
    return await asyncio.to_thread(save_image, store, product_id, user["owner"], picture)


@router.get("/{product_id}/images/{ref}")
def private_image(product_id: ProductId, ref: UUID, req: Request, store: OwnedStore, thumbnail: bool = False):
    return image_response(product_id, ref, thumbnail, req, store)


@router.post("/{product_id}/images/{ref}/cover")
def set_cover(product_id: ProductId, ref: UUID, user: MerchantUser, store: OwnedStore):
    with db() as connection:
        lock_store(connection, store)
        row = connection.execute(
            "SELECT featured FROM product_image WHERE store_id=%s AND product_id=%s AND id=%s",
            (store, product_id, ref),
        ).fetchone()
        if not row:
            raise HTTPException(404, "商品图片不存在")
        if not row["featured"]:
            connection.execute(
                "UPDATE product_image SET featured=false WHERE store_id=%s AND product_id=%s AND featured",
                (store, product_id),
            )
            connection.execute("UPDATE product_image SET featured=true WHERE id=%s", (ref,))
            record(connection, {"id": store}, user["owner"], "PRODUCT_IMAGE_FEATURED", {
                "product_id": product_id, "image_id": str(ref),
            })
        return private_gallery(connection, store, product_id)


@router.post("/{product_id}/images/{ref}/remove")
def remove(product_id: ProductId, ref: UUID, user: MerchantUser, store: OwnedStore):
    with db() as connection:
        lock_store(connection, store)
        row = connection.execute(
            "DELETE FROM product_image WHERE store_id=%s AND product_id=%s AND id=%s RETURNING id",
            (store, product_id, ref),
        ).fetchone()
        if row:
            record(connection, {"id": store}, user["owner"], "PRODUCT_IMAGE_REMOVED", {
                "product_id": product_id, "image_id": str(ref),
            })
        return private_gallery(connection, store, product_id)
