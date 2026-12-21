"""Published CC Shop musical instrument catalog with multi-facet search and specialty stores."""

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
from .public_catalog import DISPLAY_CATEGORIES, PRODUCTS

router = APIRouter(prefix="/api/catalog")
BRAND = 83099

CategoryFilter = Literal[
    "全部",
    "吉他与贝斯",
    "键盘与合成器",
    "管弦与打击乐",
    "音频与效果器",
    "琴弦与配件",
]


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


def rating_summaries(product_ids):
    if not product_ids:
        return {}
    with db() as connection:
        rows = connection.execute(
            """SELECT product_id,
                      ROUND(AVG(rating)::numeric, 1) AS rating_avg,
                      COUNT(*) AS review_count
               FROM product_review
               WHERE product_id = ANY(%s)
               GROUP BY product_id""",
            (list(product_ids),),
        ).fetchall()
    return {
        int(row["product_id"]): {
            "rating_avg": float(row["rating_avg"]),
            "review_count": int(row["review_count"]),
        }
        for row in rows
    }


def card(product, image_url=None, rating=None):
    reference = PRODUCTS.get(product["id"])
    spec = reference["specifications"][0] if reference and reference["specifications"] else None
    subtitle = (product.get("sub_title") or product.get("subTitle") or "").strip()
    summary = (
        f'{spec["name"]} · {spec["value"]}'
        if spec
        else (subtitle[:42] if subtitle else None)
    )
    stock_total = product.get("stock_total")
    return {
        "id": product["id"],
        "name": product["name"],
        "brand": product.get("brand_name") or product.get("brandName") or (reference["brand"] if reference else "CC Shop"),
        "category": product["productCategoryName"],
        "price_cents": cents(product["price"]),
        "summary": summary,
        "description": (reference.get("description") if reference else None) or subtitle or None,
        "stock_total": int(stock_total) if stock_total is not None else None,
        "image_url": image_url,
        "rating_avg": rating["rating_avg"] if rating else None,
        "review_count": rating["review_count"] if rating else 0,
    }


def sellers(product_ids):
    if not product_ids:
        return {}
    with db() as connection:
        stores = connection.execute(
            """SELECT id,name,note,manages_legacy_catalog,agent_enabled
               FROM merchant_store
               WHERE shop='mall' AND status='APPROVED'"""
        ).fetchall()
    if not stores:
        return {}
    names = {}
    for row in stores:
        seller = {
            "id": str(row["id"]),
            "name": row["name"],
            "note": row["note"] or "",
            "agent_enabled": bool(row["agent_enabled"]),
        }
        names[seller["id"]] = seller
        if row["manages_legacy_catalog"]:
            names[None] = seller
    result = merchant_backend("public", "public", {"ids": product_ids})
    return {row["id"]: names.get(row["store_id"]) for row in result["items"]}


def list_shops():
    with db() as connection:
        stores = connection.execute(
            """SELECT s.id,s.name,s.note,s.manages_legacy_catalog,s.agent_enabled,
                      COALESCE(array_length(s.permissions, 1), 0) AS permissions_count
               FROM merchant_store s
               JOIN account a ON a.name=s.owner
               WHERE s.shop='mall' AND s.status='APPROVED' AND a.active
               ORDER BY s.created ASC"""
        ).fetchall()
    if not stores:
        return []
    counts = merchant_backend(
        "public",
        "shop_counts",
        {
            "stores": [
                {"id": str(s["id"]), "legacy": bool(s["manages_legacy_catalog"])}
                for s in stores
            ]
        },
    ).get("counts", {})
    return [
        {
            "id": str(s["id"]),
            "name": s["name"],
            "note": s["note"] or "CC Shop 认证合作乐器行",
            "agent_enabled": bool(s["agent_enabled"]),
            "permissions_count": int(s["permissions_count"]),
            "product_count": int(counts.get(str(s["id"]), 0)),
        }
        for s in stores
    ]


def product_specs(data):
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
    rows = await asyncio.gather(
        *(fetch(f"/product/detail/{i}") for i in range(83000, 83012))
    )
    visible = [row["product"] for row in rows if published(row.get("product"))]
    ids = [p["id"] for p in visible]
    images, ratings = await asyncio.gather(
        asyncio.to_thread(cover_images, ids),
        asyncio.to_thread(rating_summaries, ids),
    )
    return [card(p, images.get(p["id"]), ratings.get(p["id"])) for p in visible]


@router.get("/shops")
async def shops():
    return {"items": await asyncio.to_thread(list_shops)}


@router.get("/browse")
async def browse(
    keyword: str = Query(default="", max_length=80),
    category: CategoryFilter = "全部",
    sort: Literal["featured", "low", "high"] = "featured",
    page: int = Query(default=1, ge=1, le=1000),
    store: UUID | None = None,
    brand: str = Query(default="", max_length=64),
    min_price: int | None = Query(default=None, ge=0, le=100000000),
    max_price: int | None = Query(default=None, ge=0, le=100000000),
    in_stock: bool = False,
):
    seller_info = None
    legacy = False
    if store:
        with db() as connection:
            row = connection.execute(
                """SELECT id,name,note,manages_legacy_catalog,agent_enabled
                   FROM merchant_store
                   WHERE id=%s AND shop='mall' AND status='APPROVED'""",
                (store,),
            ).fetchone()
        if row is None:
            raise HTTPException(404, "店铺不存在")
        legacy = bool(row["manages_legacy_catalog"])
        seller_info = {
            "id": str(row["id"]),
            "name": row["name"],
            "note": row["note"] or "",
            "agent_enabled": bool(row["agent_enabled"]),
        }

    result = await asyncio.to_thread(
        merchant_backend,
        "public",
        "browse",
        {
            "store": str(store) if store else None,
            "legacy": legacy,
            "keyword": keyword.strip(),
            "category": category,
            "brand": brand.strip(),
            "min_price": min_price,
            "max_price": max_price,
            "in_stock": in_stock,
            "sort": sort,
            "page": page,
        },
    )
    ids = [p["id"] for p in result["items"]]
    if seller_info:
        images, ratings = await asyncio.gather(
            asyncio.to_thread(cover_images, ids),
            asyncio.to_thread(rating_summaries, ids),
        )
        items = [
            {**card(p, images.get(p["id"]), ratings.get(p["id"])), "seller": seller_info}
            for p in result["items"]
        ]
    else:
        merchants, images, ratings = await asyncio.gather(
            asyncio.to_thread(sellers, ids),
            asyncio.to_thread(cover_images, ids),
            asyncio.to_thread(rating_summaries, ids),
        )
        items = [
            {**card(p, images.get(p["id"]), ratings.get(p["id"])), "seller": merchants.get(p["id"])}
            for p in result["items"]
        ]

    payload = {
        "items": items,
        "total": result["total"],
        "page": page,
        "page_size": 24,
        "facets": {
            "categories": list(DISPLAY_CATEGORIES),
            "category_counts": result.get("category_counts", {}),
            "brands": result.get("brands", []),
        },
    }
    if seller_info:
        payload["seller"] = seller_info
    return payload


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
        "brand": (public["brand"] if public else None) or p.get("brandName") or "CC Shop",
        "description": (public.get("description") if public else None) or (p.get("subTitle") or "").strip() or None,
        "specifications": public["specifications"] if public else product_specs(data),
        "source": public.get("source") if public else None,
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
