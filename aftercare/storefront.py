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
    int_ids = [int(pid) for pid in product_ids if str(pid).isdecimal()]
    pg_store_map: dict[int, str] = {}
    if int_ids:
        with db() as connection:
            p_rows = connection.execute(
                """SELECT DISTINCT product_id, store_id::text AS sid
                   FROM product_image
                   WHERE product_id = ANY(%s) AND store_id IS NOT NULL""",
                (int_ids,),
            ).fetchall()
        for pr in p_rows:
            pg_store_map[int(pr["product_id"])] = str(pr["sid"])
    resolved = {pid: names.get(sid) for pid, sid in pg_store_map.items() if sid in names}
    missing = [pid for pid in int_ids if pid not in resolved]
    if missing:
        result = merchant_backend("public", "public", {"ids": missing})
        for row in result["items"]:
            resolved[row["id"]] = names.get(row["store_id"])
    return resolved


def list_shops():
    from .amap import store_location_info

    with db() as connection:
        stores = connection.execute(
            """SELECT s.id,s.owner,s.name,s.note,s.manages_legacy_catalog,s.agent_enabled,
                      COALESCE(s.pickup_address,'') AS pickup_address,
                      COALESCE(s.pickup_city,'') AS pickup_city,
                      COALESCE(s.pickup_location,'') AS pickup_location,
                      COALESCE(s.pickup_hours,'') AS pickup_hours,
                      COALESCE(s.pickup_phone,'') AS pickup_phone,
                      COALESCE(array_length(s.permissions, 1), 0) AS permissions_count
               FROM merchant_store s
               JOIN account a ON a.name=s.owner
               WHERE s.shop='mall' AND s.status='APPROVED' AND a.active
               ORDER BY s.created ASC"""
        ).fetchall()
        followers = {}
        try:
            frows = connection.execute(
                "SELECT target_id, COUNT(*) AS cnt FROM user_favorite WHERE target_type='shop' GROUP BY target_id"
            ).fetchall()
            followers = {str(r["target_id"]): int(r["cnt"]) for r in frows}
        except (OSError, ValueError, KeyError, TypeError, RuntimeError):
            followers = {}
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
    out = []
    for s in stores:
        sid = str(s["id"])
        loc = store_location_info(s["owner"], s["name"], db_row=s)
        out.append(
            {
                "id": sid,
                "name": s["name"],
                "note": s["note"] or "认证合作琴行",
                "city": loc.get("city") or "",
                "agent_enabled": bool(s["agent_enabled"]),
                "permissions_count": int(s["permissions_count"]),
                "product_count": int(counts.get(sid, 0)),
                "follower_count": followers.get(sid, 0),
            }
        )
    return out


def shop_profile(store_id: UUID, viewer: str | None = None):
    from .amap import store_location_info
    from .time_format import utc_text

    with db() as connection:
        row = connection.execute(
            """SELECT s.id, s.owner, s.name, s.note, s.created, s.manages_legacy_catalog, s.agent_enabled,
                      COALESCE(s.pickup_address,'') AS pickup_address,
                      COALESCE(s.pickup_city,'') AS pickup_city,
                      COALESCE(s.pickup_location,'') AS pickup_location,
                      COALESCE(s.pickup_hours,'') AS pickup_hours,
                      COALESCE(s.pickup_phone,'') AS pickup_phone
               FROM merchant_store s
               JOIN account a ON a.name=s.owner
               WHERE (s.id::text=%s OR s.owner=%s) AND s.shop='mall' AND s.status='APPROVED' AND a.active""",
            (str(store_id), str(store_id)),
        ).fetchone()
        if not row:
            raise HTTPException(404, "店铺不存在")
        sid = str(row["id"])
        follower_count = 0
        is_followed = False
        try:
            follower_count = int(
                connection.execute(
                    "SELECT COUNT(*) AS cnt FROM user_favorite WHERE target_type='shop' AND target_id=%s",
                    (sid,),
                ).fetchone()["cnt"]
            )
            if viewer:
                is_followed = bool(
                    connection.execute(
                        "SELECT 1 FROM user_favorite WHERE owner=%s AND target_type='shop' AND target_id=%s",
                        (viewer, sid),
                    ).fetchone()
                )
        except (OSError, ValueError, KeyError, TypeError, RuntimeError):
            pass

    meta = merchant_backend(
        "public",
        "store_meta",
        {"store": sid, "legacy": bool(row["manages_legacy_catalog"])},
    )
    pids = meta.get("product_ids") or []
    pnames = meta.get("product_names") or {}
    rating_avg = None
    review_count = 0
    reviews = []
    if pids:
        with db() as connection:
            agg = connection.execute(
                """SELECT ROUND(AVG(rating)::numeric, 1) AS avg, COUNT(*) AS cnt
                   FROM product_review WHERE product_id = ANY(%s)""",
                (pids,),
            ).fetchone()
            if agg and agg["cnt"]:
                rating_avg = float(agg["avg"])
                review_count = int(agg["cnt"])
            rev_rows = connection.execute(
                """SELECT id, product_id, owner, rating, variant_label, comment, verified_purchase, created
                   FROM product_review WHERE product_id = ANY(%s)
                   ORDER BY verified_purchase DESC, created DESC LIMIT 20""",
                (pids,),
            ).fetchall()
        imgs = cover_images([int(r["product_id"]) for r in rev_rows]) if rev_rows else {}
        for r in rev_rows:
            owner_name = r["owner"]
            masked = owner_name if len(owner_name) <= 3 else owner_name[:2] + "***" + owner_name[-1]
            pid = int(r["product_id"])
            reviews.append(
                {
                    "id": str(r["id"]),
                    "product_id": pid,
                    "product_name": pnames.get(str(pid), f"商品 #{pid}"),
                    "product_image": imgs.get(pid),
                    "author": masked,
                    "rating": int(r["rating"]),
                    "variant_label": r["variant_label"],
                    "comment": r["comment"],
                    "verified_purchase": bool(r["verified_purchase"]),
                    "created_at": utc_text(r["created"]),
                }
            )

    loc = store_location_info(row["owner"], row["name"], db_row=row)
    return {
        "id": sid,
        "name": row["name"],
        "note": row["note"] or "",
        "created_at": utc_text(row["created"]),
        "product_count": int(meta.get("product_count") or 0),
        "category_counts": meta.get("category_counts") or {},
        "brands": meta.get("brands") or [],
        "rating_avg": rating_avg,
        "review_count": review_count,
        "follower_count": follower_count,
        "is_followed": is_followed,
        "pickup": loc,
        "reviews": reviews,
    }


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


@router.get("/shops/{store_id}")
async def shop_detail(store_id: str, request: Request):
    from . import auth

    viewer = None
    try:
        viewer = auth.session(request)["owner"]
    except HTTPException:
        pass
    return await asyncio.to_thread(shop_profile, store_id, viewer)


@router.get("/browse")
async def browse(
    keyword: str = Query(default="", max_length=80),
    category: CategoryFilter = "全部",
    sort: Literal["featured", "newest", "low", "high"] = "featured",
    page: int = Query(default=1, ge=1, le=1000),
    store: str | None = None,
    brand: str = Query(default="", max_length=64),
    min_price: int | None = Query(default=None, ge=0, le=100000000),
    max_price: int | None = Query(default=None, ge=0, le=100000000),
    in_stock: bool = False,
):
    import time as _time
    from .semantic_cache import BROWSE_CACHE

    cache_key = f"{store or ''}|{keyword.strip().lower()}|{category}|{sort}|{page}|{brand.strip().lower()}|{min_price}|{max_price}|{int(in_stock)}"
    cached_browse = BROWSE_CACHE.get(cache_key)
    if cached_browse is not None:
        return cached_browse
    _t0 = _time.perf_counter()

    seller_info = None
    legacy = False
    if store:
        try:
            store = UUID(str(store))
        except ValueError:
            with db() as _c:
                _srow = _c.execute(
                    "SELECT id FROM merchant_store WHERE owner=%s AND shop='mall' AND status='APPROVED'",
                    (str(store),),
                ).fetchone()
            if not _srow:
                raise HTTPException(404, "店铺不存在或尚未上线")
            store = _srow["id"]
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
    BROWSE_CACHE.put(cache_key, payload, ttl_seconds=45.0, compute_ms=(_time.perf_counter() - _t0) * 1000.0)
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



def derived_specs(product: dict, skus: list[dict]) -> list[dict]:
    """Build structured technical specifications for catalog products lacking legacy MySQL attribute rows."""
    name = (product.get("name") or "").strip()
    brand = (product.get("brandName") or product.get("brand_name") or "CC Shop").strip()
    cat = (product.get("productCategoryName") or product.get("product_category_name") or "专业乐器").strip()
    sub = (product.get("subTitle") or product.get("sub_title") or "").strip()
    labels = [
        variant_label(s.get("spData"), s.get("skuCode", ""))
        for s in skus
        if s.get("skuCode")
    ]
    specs = [
        {"name": "品牌", "value": brand},
        {"name": "乐器品类", "value": cat},
    ]
    if labels:
        specs.append({"name": "可选规格", "value": " / ".join(labels[:4])})
    # Extract concrete musical hardware highlight from subtitle
    if sub:
        first_clause = sub.split("。")[0].split("，")[0].strip()
        if first_clause:
            specs.append({"name": "核心结构与配置", "value": first_clause[:64]})
    if any(k in name for k in ("吉他", "贝斯", "尤克里里", "提琴")):
        specs.append({"name": "出货调校", "value": "技师出库前校准弦距、八度音准与琴颈曲度"})
    elif any(k in name for k in ("钢琴", "合成器", "键盘", "MIDI")):
        specs.append({"name": "供电与质保", "value": "国行 220V 适配电源 · 品牌官方联保"})
    elif any(k in name for k in ("鼓", "镲")):
        specs.append({"name": "包装保护", "value": "加厚防震瓦楞 / 定制木架安全发运"})
    elif any(k in name for k in ("话筒", "监听", "耳机", "声卡", "效果器", "音箱")):
        specs.append({"name": "品控检定", "value": "原厂防伪序列号可查 · 棚测频响检定"})
    else:
        specs.append({"name": "正品保障", "value": "品牌授权行货 · 含原厂包装及配件"})
    specs.append({"name": "履约与售后", "value": "支持顺丰保价专递或门店自提试音 · 签收 7 天无理由退货"})
    return specs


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
        "specifications": (public["specifications"] if public else product_specs(data)) or derived_specs(p, data.get("skuStockList") or []),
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
