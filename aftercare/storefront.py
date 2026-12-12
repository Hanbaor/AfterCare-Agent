"""Published catalog with bounded, server-side searches against mall."""

import asyncio
import json
from decimal import Decimal
from typing import Literal
from uuid import UUID
import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from .db import db
from .merchants import merchant_backend
from .product_images import ProductId, cover_images, image_response, public_gallery
from .public_catalog import PRODUCTS

router = APIRouter(prefix="/api/catalog")
BRAND = 83099


async def fetch(path, **params):
    try:
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:18785", trust_env=False, timeout=8
        ) as client:
            response = await client.get(path, params=params)
            if response.status_code == 404:
                raise HTTPException(404, "商品不存在或已下架")
            response.raise_for_status()
            result = response.json(parse_float=Decimal)
            if result.get("code") != 200:
                raise ValueError("catalog unavailable")
            return result["data"]
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise HTTPException(503, "商品目录暂时无法读取，请稍后重试") from exc


def cents(amount):
    return int(Decimal(amount) * 100) if amount is not None else None


def card(product, image_url=None):
    reference = PRODUCTS.get(product["id"])
    spec = reference["specifications"][0] if reference and reference["specifications"] else None
    return {
        "id": product["id"],
        "name": product["name"],
        "category": product["productCategoryName"],
        "price_cents": cents(product["price"]),
        "summary": f'{spec["name"]} · {spec["value"]}' if spec else None,
        "image_url": image_url,
    }


def sellers(product_ids):
    if not product_ids:
        return {}
    with db() as connection:
        stores = connection.execute(
            """SELECT id,name,manages_legacy_catalog FROM merchant_store
               WHERE shop='mall' AND status='APPROVED'"""
        ).fetchall()
    if not stores:
        return {}
    names = {}
    for row in stores:
        seller = {"id": str(row["id"]), "name": row["name"]}
        names[seller["id"]] = seller
        if row["manages_legacy_catalog"]:
            names[None] = seller
    result = merchant_backend("public", "public", {"ids": product_ids})
    return {row["id"]: names.get(row["store_id"]) for row in result["items"]}


def seller_catalog(store_id, keyword, category, sort, page):
    with db() as connection:
        store = connection.execute(
            """SELECT id,name,manages_legacy_catalog FROM merchant_store
               WHERE id=%s AND shop='mall' AND status='APPROVED'""",
            (store_id,),
        ).fetchone()
    if store is None:
        raise HTTPException(404, "店铺不存在")
    result = merchant_backend("public", "public", {
        "store": str(store_id), "legacy": store["manages_legacy_catalog"],
        "keyword": keyword, "category": category, "sort": sort, "page": page,
    })
    seller = {"id": str(store_id), "name": store["name"]}
    images = cover_images([p["id"] for p in result["items"]])
    return {
        "items": [{**card(p, images.get(p["id"])), "seller": seller} for p in result["items"]],
        "seller": seller, "total": result["total"], "page": page, "page_size": 24,
    }


def product_specs(data):
    # Option lists describe possible inputs, not facts about this product.
    names = {
        row["id"]: row.get("name")
        for row in data.get("productAttributeList", [])
        if row.get("type") == 1
    }
    result = []
    for value in data.get("productAttributeValueList", []):
        name = names.get(value.get("productAttributeId"))
        text = value.get("value")
        if name and isinstance(text, str) and text.strip():
            result.append({"name": name, "value": text.strip()})
    return result


def published(product):
    return (
        product
        and product.get("brandId") == BRAND
        and product.get("deleteStatus") == 0
        and product.get("publishStatus") == 1
    )


@router.get("")
async def products():
    # Compatibility endpoint for the original demonstration collection.
    rows = await asyncio.gather(
        *(fetch(f"/product/detail/{i}") for i in range(83000, 83012))
    )
    visible = [row["product"] for row in rows if published(row.get("product"))]
    images = await asyncio.to_thread(cover_images, [p["id"] for p in visible])
    return [card(p, images.get(p["id"])) for p in visible]


@router.get("/browse")
async def browse(
    keyword: str = Query(default="", max_length=80),
    category: Literal["全部", "数码配件", "日常随行", "居家用品"] = "全部",
    sort: Literal["featured", "low", "high"] = "featured",
    page: int = Query(default=1, ge=1, le=1000),
    store: UUID | None = None,
):
    if store:
        return await asyncio.to_thread(seller_catalog, store, keyword, category, sort, page)
    params = {
        "brandId": BRAND,
        "pageNum": page,
        "pageSize": 24,
        "sort": {"featured": 1, "low": 3, "high": 4}[sort],
        "keyword": keyword,
    }
    if category != "全部":
        params["productCategoryId"] = 83100 + [
            "数码配件",
            "日常随行",
            "居家用品",
        ].index(category)
    result = await fetch("/product/search", **params)
    ids = [p["id"] for p in result["list"]]
    merchants, images = await asyncio.gather(
        asyncio.to_thread(sellers, ids), asyncio.to_thread(cover_images, ids)
    )
    return {
        "items": [
            {**card(p, images.get(p["id"])), "seller": merchants.get(p["id"])}
            for p in result["list"]
        ],
        "total": result["total"],
        "page": page,
        "page_size": 24,
    }


def variant_label(raw, fallback):
    try:
        values = json.loads(raw or "[]")
        return (
            " / ".join(
                str(v["value"])
                for v in values
                if isinstance(v, dict) and v.get("value")
            )
            or fallback
        )
    except (ValueError, TypeError):
        return fallback


@router.get("/{product_id}")
async def detail(product_id: int):
    data = await fetch(f"/product/detail/{product_id}")
    p = data.get("product") or {}
    if not published(p):
        raise HTTPException(404, "商品不存在或已下架")
    public = PRODUCTS.get(product_id)
    merchants, gallery = await asyncio.gather(
        asyncio.to_thread(sellers, [product_id]), asyncio.to_thread(public_gallery, product_id)
    )
    return {
        **card(p, gallery[0]["thumbnail_url"] if gallery else None),
        "images": gallery,
        "brand": p.get("brandName") or None,
        "specifications": public["specifications"] if public else product_specs(data),
        "source": public["source"] if public else None,
        "market_source": public.get("market_source") if public else None,
        "image_source": public.get("image_source") if public else None,
        "seller": merchants.get(product_id),
        "variants": [
            {
                "sku": s["skuCode"],
                "label": variant_label(s.get("spData"), s["skuCode"]),
                "price_cents": cents(s["price"]),
                "stock": max(0, (s["stock"] or 0) - (s.get("lockStock") or 0)),
            }
            for s in data["skuStockList"]
        ],
    }


@router.get("/{product_id}/images/{ref}")
async def catalog_image(product_id: ProductId, ref: UUID, request: Request, thumbnail: bool = False):
    data = await fetch(f"/product/detail/{product_id}")
    if not published(data.get("product")):
        raise HTTPException(404, "商品图片不存在")
    return await asyncio.to_thread(image_response, product_id, ref, thumbnail, request)
