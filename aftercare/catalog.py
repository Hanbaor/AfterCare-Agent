"""Read-only mall catalog connector. No model-authored prices, stock or specifications."""

import json
from concurrent.futures import ThreadPoolExecutor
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


from .semantic_cache import _BoundedTTLCache

_DETAIL_CACHE = _BoundedTTLCache(max_entries=256)


def detail(s, product_id):
    supported(s)
    cache_key = f"{s.shop}:{product_id}"
    cached = _DETAIL_CACHE.get(cache_key)
    if cached is not None:
        return cached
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
                "price_yuan": f"¥{int(Decimal(row['price']) * 100) / 100:,.2f}",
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
    min_c = min((v["price_cents"] for v in available), default=None)
    result = {
        **card(product),
        "brand": product.get("brandName") or None,
        "specifications": reference["specifications"] if reference else product_specs(data),
        "source": reference.get("source") if reference else None,
        "url": f"/products/{product_id}",
        "variants": variants,
        "available": bool(available),
        "price_cents": min_c,
        "price_yuan": (f"¥{min_c / 100:,.2f}" if min_c is not None else None),
        "specification_note": "仅列出商城已维护的规格；未提供的品牌、性能及适用场景不可推断。",
    }
    _DETAIL_CACHE.put(cache_key, result, ttl_seconds=30.0, compute_ms=95.0)
    return result


_SEARCH_SYNONYMS = {
    "电容麦": "电容",
    "电容麦克风": "电容",
    "人声电容麦": "电容",
    "录音话筒": "电容",
    "录人声": "电容",
    "麦架": "话筒支架",
    "卡农": "XLR",
    "卡农线": "XLR",
    "话筒线": "XLR",
    "麦克风线": "XLR",
    "音频线": "XLR",
    "录音线": "XLR",
    "平衡线": "XLR",
    "XLR线": "XLR",
}


def search(s, keyword, max_price_cents=None, limit=4):
    supported(s)
    eff_kw = _SEARCH_SYNONYMS.get((keyword or "").strip(), (keyword or "").strip())
    raw = fetch(
        "/product/search",
        brandId=BRAND,
        keyword=eff_kw,
        pageNum=1,
        pageSize=24,
        sort=3,
    )
    candidates = [p for p in raw["list"] if published(p)]
    seen_ids = {int(p["id"]) for p in candidates}
    kw_clean = (keyword or "").strip()
    # 声卡 queries must also include 音频接口 / 录音接口 (e.g. Focusrite Scarlett 2i2 ¥1,499, Audient iD14 ¥1,999)
    if "声卡" in kw_clean:
        for alias in ("音频接口", "录音接口"):
            try:
                alias_raw = fetch(
                    "/product/search",
                    brandId=BRAND,
                    keyword=alias,
                    pageNum=1,
                    pageSize=12,
                    sort=3,
                )
                for p in alias_raw["list"]:
                    if published(p) and int(p["id"]) not in seen_ids:
                        candidates.append(p)
                        seen_ids.add(int(p["id"]))
            except (OSError, ValueError, RuntimeError, KeyError, TypeError):
                pass
        # Sort blended audio interfaces by catalog price ascending so affordable interfaces appear first
        candidates.sort(key=lambda x: float(x.get("price") or 999999))
    # 线材 queries: boost balanced XLR cables & exclude wireless systems ("无线" falsely matches "%线%") and mics
    is_cable_query = (
        any(k in kw_clean for k in ("线材", "音频线", "录音线", "平衡线", "卡农", "话筒线", "麦克风线", "XLR"))
        and "无线" not in kw_clean
    )
    if is_cable_query:
        try:
            xlr_raw = fetch(
                "/product/search",
                brandId=BRAND,
                keyword="XLR",
                pageNum=1,
                pageSize=8,
                sort=3,
            )
            xlr_hits = [
                p for p in xlr_raw["list"]
                if published(p)
                and any(k in str(p.get("name") or "") for k in ("线", "XLR", "卡农", "Canare", "Mogami"))
                and "无线" not in str(p.get("name") or "")
            ]
            xlr_ids = {int(p["id"]) for p in xlr_hits}
            rest = [
                p for p in candidates
                if int(p["id"]) not in xlr_ids
                and "无线" not in str(p.get("name") or "")
                and any(k in str(p.get("name") or "") for k in ("线", "XLR", "卡农", "Canare", "Mogami"))
            ]
            candidates = xlr_hits + rest
            seen_ids = {int(p["id"]) for p in candidates}
        except (OSError, ValueError, RuntimeError, KeyError, TypeError):
            pass
    if len(candidates) < limit:
        try:
            from .semantic_catalog import hybrid_product_search

            sem = hybrid_product_search(keyword, limit=8, max_price_cents=max_price_cents)
            for hit in sem.get("items") or []:
                pid = int(hit["id"])
                hit_name = str(hit.get("name") or "")
                if is_cable_query and ("无线" in hit_name or not any(k in hit_name for k in ("线", "XLR", "卡农", "Canare", "Mogami"))):
                    continue
                if pid not in seen_ids:
                    candidates.append({"id": pid})
                    seen_ids.add(pid)
        except (OSError, ValueError, RuntimeError, KeyError, TypeError):
            pass
    primary_inst_re = __import__("re").compile(
        r"电吉他|民谣吉他|古典吉他|吉他|电贝斯|贝斯|钢琴|电钢琴|数码钢琴|舞台电钢|合成器|小提琴|大提琴|古筝|电子鼓|爵士鼓|萨克斯|电容麦|动圈麦|话筒|麦克风|声卡|音频接口"
    )
    accessory_kw_re = __import__("re").compile(
        r"琴弦|变调夹|背带|拨片|琴包|琴箱|调音器|节拍器|松香|鼓棒|支架|防喷|防反射|线材|连接线|护理|防尘罩|踏板"
    )
    if primary_inst_re.search(keyword) and not accessory_kw_re.search(keyword):
        primary_cands = [p for p in candidates if not accessory_kw_re.search(str(p.get("name") or ""))]
        accessory_cands = [p for p in candidates if accessory_kw_re.search(str(p.get("name") or ""))]
        if len(primary_cands) < limit:
            try:
                from .semantic_catalog import hybrid_product_search

                sem = hybrid_product_search(keyword, limit=8, max_price_cents=max_price_cents)
                for hit in sem.get("items") or []:
                    pid = int(hit["id"])
                    if pid not in seen_ids and not accessory_kw_re.search(str(hit.get("name") or "")):
                        primary_cands.append({"id": pid, "name": hit.get("name", "")})
                        seen_ids.add(pid)
            except (OSError, ValueError, RuntimeError, KeyError, TypeError):
                pass
        candidates = primary_cands + accessory_cands
    batch_ids = [int(p["id"]) for p in candidates[: min(len(candidates), max(8, limit * 2))]]
    details_by_id: dict[int, dict] = {}
    if len(batch_ids) <= 1:
        for pid in batch_ids:
            details_by_id[pid] = detail(s, pid)
    else:
        with ThreadPoolExecutor(max_workers=min(6, len(batch_ids))) as pool:
            futs = {pid: pool.submit(detail, s, pid) for pid in batch_ids}
            for pid, fut in futs.items():
                try:
                    details_by_id[pid] = fut.result()
                except Exception:
                    continue
    items = []
    for pid in batch_ids:
        item = details_by_id.get(pid)
        if not item:
            continue
        item = {**item}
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
        item["price_yuan"] = f"¥{item['price_cents'] / 100:,.2f}"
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
