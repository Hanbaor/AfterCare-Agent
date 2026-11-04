"""Public shopping pages read published product facts from mall-portal."""

from decimal import Decimal

import httpx
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/catalog")
BRAND = 83099


async def fetch(path, **params):
    try:
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:18785", trust_env=False, timeout=5
        ) as client:
            response = await client.get(path, params=params)
            response.raise_for_status()
            result = response.json(parse_float=Decimal)
            if result.get("code") != 200:
                raise ValueError("catalog unavailable")
            return result["data"]
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise HTTPException(503, "商品目录暂时无法读取，请稍后重试") from exc


def cents(amount):
    return int(Decimal(amount) * 100) if amount is not None else None


def card(p):
    return {
        "id": p["id"],
        "name": p["name"],
        "category": p["productCategoryName"],
        "price_cents": cents(p["price"]),
    }


@router.get("")
async def products():
    data = await fetch(
        "/product/search", brandId=BRAND, pageNum=1, pageSize=100, sort=1
    )
    return sorted((card(p) for p in data["list"]), key=lambda p: p["id"])


@router.get("/{product_id}")
async def detail(product_id: int):
    # Validate publication before calling mall's unscoped primary-key detail endpoint.
    published = await products()
    item = next((p for p in published if p["id"] == product_id), None)
    if not item:
        raise HTTPException(404, "商品不存在或已下架")
    data = await fetch(f"/product/detail/{product_id}")
    p = data.get("product") or {}
    if (
        p.get("brandId") != BRAND
        or p.get("deleteStatus") != 0
        or p.get("publishStatus") != 1
    ):
        raise HTTPException(404, "商品已下架")
    return {
        **card(p),
        "variants": [
            {"sku": s["skuCode"], "price_cents": cents(s["price"]), "stock": max(0,(s["stock"] or 0) - (s.get("lockStock") or 0))}
            for s in data["skuStockList"]
        ],
    }
