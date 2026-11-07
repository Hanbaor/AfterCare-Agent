"""Published catalog with bounded, server-side searches against mall."""

import asyncio
import json
from decimal import Decimal
from typing import Literal
import httpx
from fastapi import APIRouter, HTTPException, Query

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


def card(product):
    return {
        "id": product["id"],
        "name": product["name"],
        "category": product["productCategoryName"],
        "price_cents": cents(product["price"]),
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
    return [card(row["product"]) for row in rows if published(row.get("product"))]


@router.get("/browse")
async def browse(
    keyword: str = Query(default="", max_length=80),
    category: Literal["全部", "数码配件", "日常随行", "居家用品"] = "全部",
    sort: Literal["featured", "low", "high"] = "featured",
    page: int = Query(default=1, ge=1, le=1000),
):
    params = {
        "brandId": BRAND,
        "pageNum": page,
        "pageSize": 24,
        "sort": {"featured": 0, "low": 3, "high": 4}[sort],
        "keyword": keyword,
    }
    if category != "全部":
        params["productCategoryId"] = 83100 + [
            "数码配件",
            "日常随行",
            "居家用品",
        ].index(category)
    result = await fetch("/product/search", **params)
    return {
        "items": [card(p) for p in result["list"]],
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
    return {
        **card(p),
        "brand": p.get("brandName") or None,
        "specifications": product_specs(data),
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
