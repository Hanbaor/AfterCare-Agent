"""Read-only mall catalog connector. No model-authored prices, stock or specifications."""

import json
from decimal import Decimal
from urllib.parse import urlencode
import httpx
from .contracts import BusinessError
from .public_catalog import PRODUCTS
from .storefront import BRAND, card, published, variant_label, product_specs


def supported(s):
    if s.shop != "mall":
        raise BusinessError(
            "CAPABILITY_UNAVAILABLE", "当前商店尚未提供可查询的在售商品目录"
        )


def fetch(path, **params):
    with httpx.Client(
        base_url="http://127.0.0.1:18785", trust_env=False, timeout=10
    ) as client:
        response = client.get(path, params=params)
    if response.status_code == 404:
        raise BusinessError("NOT_FOUND", "商品不存在或已下架")
    response.raise_for_status()
    try:
        body = response.json(parse_float=Decimal)
        if body.get("code") != 200:
            raise ValueError("invalid catalog envelope")
        return body["data"]
    except (ValueError, KeyError) as exc:
        raise BusinessError(
            "CATALOG_UNAVAILABLE", "商城暂时未返回可核实的商品信息"
        ) from exc


def detail(s, product_id):
    supported(s)
    data = fetch(f"/product/detail/{product_id}")
    product = data.get("product") or {}
    if not published(product):
        raise BusinessError("NOT_FOUND", "商品不存在或已下架")
    variants = []
    for row in data.get("skuStockList", []):
        if row.get("price") is None:
            continue
        try:
            attrs = json.loads(row.get("spData") or "[]")
        except (ValueError, TypeError):
            attrs = []
        variants.append(
            {
                "sku": row["skuCode"],
                "label": variant_label(row.get("spData"), row["skuCode"]),
                "price_cents": int(Decimal(row["price"]) * 100),
                "stock": max(0, (row.get("stock") or 0) - (row.get("lockStock") or 0)),
                "attributes": [
                    a
                    for a in attrs
                    if isinstance(a, dict)
                    and isinstance(a.get("key"), str)
                    and isinstance(a.get("value"), str)
                ]
                if isinstance(attrs, list)
                else [],
            }
        )
    available = [v for v in variants if v["stock"] > 0]
    reference = PRODUCTS.get(product_id)
    return {
        **card(product),
        "brand": product.get("brandName") or None,
        "specifications": reference["specifications"] if reference else product_specs(data),
        "source": reference.get("source") if reference else None,
        "url": f"/products/{product_id}",
        "variants": variants,
        "available": bool(available),
        "price_cents": min((v["price_cents"] for v in available), default=None),
        "specification_note": "仅列出商城已维护的规格；未提供的品牌、性能及适用场景不可推断。",
    }


def search(s, keyword, max_price_cents=None, limit=4):
    supported(s)
    raw = fetch(
        "/product/search",
        brandId=BRAND,
        keyword=keyword,
        pageNum=1,
        pageSize=24,
        sort=3,
    )
    candidates = [p for p in raw["list"] if published(p)]
    seen_ids = {int(p["id"]) for p in candidates}
    if len(candidates) < limit:
        try:
            from .semantic_catalog import hybrid_product_search

            sem = hybrid_product_search(keyword, limit=8, max_price_cents=max_price_cents)
            for hit in sem.get("items") or []:
                pid = int(hit["id"])
                if pid not in seen_ids:
                    candidates.append({"id": pid})
                    seen_ids.add(pid)
        except (OSError, ValueError, RuntimeError, KeyError, TypeError):
            pass
    items = []
    for p in candidates[:12]:
        # Search price is only a candidate hint; displayed amount and stock come from SKU detail.
        item = detail(s, int(p["id"]))
        eligible = [
            v
            for v in item["variants"]
            if v["stock"] > 0
            and (max_price_cents is None or v["price_cents"] <= max_price_cents)
        ]
        if not eligible:
            continue
        item["matching_variants"] = eligible
        item["price_cents"] = min(v["price_cents"] for v in eligible)
        items.append(item)
        if len(items) >= limit:
            break
    items.sort(key=lambda item: item["price_cents"])
    return {
        "query": keyword,
        "max_price_cents": max_price_cents,
        "items": items,
        "search_total": raw["total"],
        "coverage": "按商城价格排序，从首页最多核对 12 个候选商品的实时 SKU；不是全站穷尽筛选。",
        "browse_url": "/?" + urlencode({"q": keyword}),
        "ranking": "按当前可售规格价格从低到高，未验证性能优劣",
    }


def ideas(s, max_price_cents=None):
    """One currently saleable example from each real merchant category, not popularity claims."""
    supported(s)
    items = []
    for category in (83100, 83101, 83102, 83103, 83104):
        raw = fetch(
            "/product/search",
            brandId=BRAND,
            productCategoryId=category,
            pageNum=1,
            pageSize=6,
            sort=3,
        )
        for row in raw["list"]:
            if not published(row):
                continue
            item = detail(s, int(row["id"]))
            eligible = [
                v
                for v in item["variants"]
                if v["stock"] > 0
                and (max_price_cents is None or v["price_cents"] <= max_price_cents)
            ]
            if eligible:
                item["matching_variants"] = eligible
                item["price_cents"] = min(v["price_cents"] for v in eligible)
                items.append(item)
                break
    return {
        "items": items,
        "browse_url": "/",
        "selection": "五个器乐分类分别核对最多 6 个低价候选，不代表热销或全站穷尽。",
    }
