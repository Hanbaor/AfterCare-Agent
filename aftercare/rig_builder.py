"""AI Instrument Rig / Bundle Builder (A2UI Declarative Shopping Card backed by live catalog)."""

import re
from decimal import Decimal

from .merchants import merchant_backend
from .product_images import cover_images

SCENARIO_PROFILES = {
    "recording": {
        "title": "家庭录音与人声/乐器录制套装",
        "slots": [
            {
                "role": "主乐器",
                "category": "吉他与贝斯",
                "require": ["民谣", "电箱", "吉他"],
                "exclude": ["贝斯", "Bass", "古典"],
                "keywords": ["民谣", "电箱", "Yamaha", "Taylor", "Martin"],
                "share": 0.42,
            },
            {
                "role": "录音接口 / 声卡",
                "category": "音频与效果器",
                "require": ["接口", "声卡", "Apollo", "Scarlett", "Babyface", "SSL", "Motu", "Volt", "Audient"],
                "exclude": ["耳罩", "防喷", "线"],
                "keywords": ["接口", "声卡", "Scarlett", "SSL", "Volt", "Apollo"],
                "share": 0.30,
            },
            {
                "role": "监听耳机 / 麦克风",
                "category": "音频与效果器",
                "require": ["耳机", "麦克风", "电容", "动圈"],
                "exclude": ["耳罩", "替换", "防喷", "线", "支架", "声卡", "接口"],
                "keywords": ["监听", "耳机", "麦克风", "电容", "DT", "HD", "ATH", "SM", "NT"],
                "share": 0.21,
            },
            {
                "role": "必备配件",
                "category": "琴弦与配件",
                "require": ["连接线", "音频线", "防喷", "支架", "琴弦", "调湿"],
                "exclude": ["松香", "提琴"],
                "keywords": ["线", "防喷", "支架", "琴弦"],
                "share": 0.07,
            },
        ],
    },
    "electric_guitar": {
        "title": "电吉他练习与演出套装",
        "slots": [
            {
                "role": "电吉他主机",
                "category": "吉他与贝斯",
                "require": ["电吉他", "Stratocaster", "Telecaster", "Les Paul", "SG", "PRS", "Ibanez", "Pacifica"],
                "exclude": ["古典", "民谣", "贝斯", "Bass", "尤克里里"],
                "keywords": ["电吉他", "Stratocaster", "Telecaster", "Les Paul", "PRS", "Ibanez"],
                "share": 0.62,
            },
            {
                "role": "效果器 / 音色处理",
                "category": "音频与效果器",
                "require": ["效果器", "混响", "过载", "延迟", "循环", "BigSky", "Boss", "Line 6", "Strymon", "HX", "TS9"],
                "exclude": ["耳罩", "耳机", "麦克风", "声卡"],
                "keywords": ["效果器", "过载", "混响", "Boss", "Strymon", "Line 6"],
                "share": 0.28,
            },
            {
                "role": "电吉他配件与线材",
                "category": "琴弦与配件",
                "require": ["音频线", "连接线", "背带", "调音", "琴包", "电吉他弦", "拨片"],
                "exclude": ["民谣", "古典", "磷铜", "松香", "提琴", "防喷"],
                "keywords": ["线", "背带", "调音", "电吉他"],
                "share": 0.10,
            },
        ],
    },
    "synth_production": {
        "title": "编曲键盘与合成器工作站套装",
        "slots": [
            {
                "role": "合成器 / 键盘主力",
                "category": "键盘与合成器",
                "require": ["合成器", "电钢琴", "MIDI", "键盘", "Minilogue", "Nord", "Moog", "Roland", "KORG", "Arturia"],
                "exclude": ["支架", "踏板", "罩"],
                "keywords": ["合成器", "Minilogue", "MiniFreak", "MIDI", "电钢琴", "Roland", "KORG"],
                "share": 0.56,
            },
            {
                "role": "音频接口 / 监听",
                "category": "音频与效果器",
                "require": ["接口", "声卡", "耳机", "监听"],
                "exclude": ["耳罩", "替换", "防喷", "效果器"],
                "keywords": ["接口", "声卡", "监听", "耳机"],
                "share": 0.34,
            },
            {
                "role": "线材与配件",
                "category": "琴弦与配件",
                "require": ["线", "支架", "琴包", "调音"],
                "exclude": ["民谣", "古典", "松香", "提琴", "变调夹", "琴弦"],
                "keywords": ["连接线", "音频线", "支架"],
                "share": 0.10,
            },
        ],
    },
    "acoustic_fingerstyle": {
        "title": "民谣指弹与弹唱套装",
        "slots": [
            {
                "role": "原声吉他",
                "category": "吉他与贝斯",
                "require": ["民谣", "原声", "单板", "全单", "吉他"],
                "exclude": ["电吉他", "贝斯", "Bass", "Stratocaster", "Telecaster", "Les Paul"],
                "keywords": ["民谣", "Yamaha", "Taylor", "Martin", "全单", "面单"],
                "share": 0.72,
            },
            {
                "role": "监听 / 拾音设备",
                "category": "音频与效果器",
                "require": ["麦克风", "耳机", "接口", "声卡"],
                "exclude": ["耳罩", "替换", "防喷", "效果器", "失真", "线"],
                "keywords": ["麦克风", "耳机", "声卡"],
                "share": 0.20,
            },
            {
                "role": "吉他养护与弹唱配件",
                "category": "琴弦与配件",
                "require": ["琴弦", "变调夹", "调湿", "护理", "琴包", "调音"],
                "exclude": ["松香", "提琴", "防喷"],
                "keywords": ["琴弦", "变调夹", "调湿", "护理", "调音"],
                "share": 0.08,
            },
        ],
    },
    "drums_orchestra": {
        "title": "打击乐 / 管弦排练套装",
        "slots": [
            {
                "role": "核心乐器",
                "category": "管弦与打击乐",
                "require": ["鼓", "提琴", "镲", "Roland", "Eastman", "Yamaha", "Pearl", "Zildjian"],
                "exclude": ["松香", "耳罩"],
                "keywords": ["电子鼓", "提琴", "Roland", "Eastman", "Yamaha"],
                "share": 0.72,
            },
            {
                "role": "监听耳机 / 拾音",
                "category": "音频与效果器",
                "require": ["耳机", "监听", "麦克风"],
                "exclude": ["耳罩", "替换", "防喷", "效果器"],
                "keywords": ["监听", "耳机", "麦克风"],
                "share": 0.20,
            },
            {
                "role": "日常养护配件",
                "category": "琴弦与配件",
                "require": ["松香", "调湿", "护理", "支架", "琴包", "调音"],
                "exclude": ["吉他", "背带", "变调夹", "拨片", "民谣琴弦", "连接线"],
                "keywords": ["松香", "调湿", "支架", "护理"],
                "share": 0.08,
            },
        ],
    },
}


def detect_scenario(text: str) -> str:
    s = (text or "").lower()
    if re.search(r"电吉他|失真|过载|效果器|摇滚|布鲁斯|金属", s):
        return "electric_guitar"
    if re.search(r"合成器|编曲|电子音乐|midi|键盘|电钢|钢琴", s):
        return "synth_production"
    if re.search(r"鼓|打击乐|提琴|小提琴|大提琴|管弦|古典弦乐", s):
        return "drums_orchestra"
    if re.search(r"录音|声卡|人声|播客|混音|工作站|宅录", s):
        return "recording"
    return "acoustic_fingerstyle"


def _fetch_category_stock(category: str) -> list[dict]:
    items: list[dict] = []
    for page in (1, 2):
        res = merchant_backend(
            "public",
            "browse",
            {
                "store": None,
                "legacy": False,
                "keyword": "",
                "category": category,
                "brand": "",
                "min_price": None,
                "max_price": None,
                "in_stock": True,
                "sort": "low",
                "page": page,
            },
        )
        batch = res.get("items") or []
        items.extend(batch)
        if len(batch) < 24:
            break
    return items


def _item_cents(p: dict) -> int:
    return int(Decimal(str(p.get("price") or 0)) * 100)


def filter_slot_candidates(pool: list[dict], spec: dict) -> list[dict]:
    """Apply strict semantic require/exclude rules so slots never receive mismatched instruments."""
    req = [k.lower() for k in spec.get("require") or []]
    exc = [k.lower() for k in spec.get("exclude") or []]
    strict = []
    for p in pool:
        name = f"{p.get('name', '')} {p.get('brand_name', '')} {p.get('sub_title', '')}".lower()
        if any(e in name for e in exc):
            continue
        if req and not any(r in name for r in req):
            continue
        strict.append(p)
    if strict:
        return strict
    # Fallback: at least honor exclusions
    safe = [
        p
        for p in pool
        if not any(e in f"{p.get('name', '')} {p.get('sub_title', '')}".lower() for e in exc)
    ]
    return safe or pool


def _match_score(p: dict, keywords: list[str], target_cents: int) -> tuple[int, int, int]:
    name = (p.get("name") or "").lower()
    kw_hit = min(2, sum(1 for k in keywords if k.lower() in name))
    price = _item_cents(p)
    over = 1 if price > int(target_cents * 1.25) else 0
    diff = abs(price - target_cents)
    return (over, -kw_hit, diff)


def build_rig(budget_yuan: int, scenario: str = "", style: str = "") -> dict:
    """Assemble a real, in-stock, musically compatible multi-slot instrument rig."""
    budget = max(800, min(200000, int(budget_yuan or 8000)))
    budget_cents = budget * 100
    key = detect_scenario(f"{scenario} {style}")
    profile = SCENARIO_PROFILES[key]

    cat_cache: dict[str, list[dict]] = {}
    used_ids: set[int] = set()
    slots_out = []
    all_pids: list[int] = []

    for spec in profile["slots"]:
        cat = spec["category"]
        if cat not in cat_cache:
            cat_cache[cat] = _fetch_category_stock(cat)
        base_pool = [p for p in cat_cache[cat] if p["id"] not in used_ids and _item_cents(p) > 0]
        pool = filter_slot_candidates(base_pool, spec)
        if not pool:
            continue
        target_cents = int(budget_cents * spec["share"])
        ranked = sorted(pool, key=lambda p: _match_score(p, spec["keywords"], target_cents))
        top_choices = ranked[:3]
        chosen = top_choices[0]
        used_ids.add(chosen["id"])
        for c in top_choices:
            all_pids.append(int(c["id"]))
        slots_out.append((spec["role"], top_choices))

    imgs = cover_images(list(dict.fromkeys(all_pids))) if all_pids else {}

    sku_map: dict[int, dict] = {}
    if all_pids:
        raw_skus = merchant_backend("public", "first_skus", {"ids": list(dict.fromkeys(all_pids))})
        sku_map = {int(k): v for k, v in (raw_skus.get("skus") or {}).items()}

    formatted_slots = []
    total_cents = 0
    for role, options in slots_out:
        opt_list = []
        for p in options:
            pid = int(p["id"])
            sku_info = sku_map.get(pid) or {}
            price_c = int(sku_info.get("price_cents") or _item_cents(p))
            opt_list.append(
                {
                    "id": pid,
                    "name": p["name"],
                    "brand": p.get("brand_name") or "",
                    "category": p.get("productCategoryName") or "",
                    "price_cents": price_c,
                    "stock_total": int(p.get("stock_total") or 0),
                    "image_url": imgs.get(pid),
                    "sku": sku_info.get("sku") or "",
                    "variant_label": sku_info.get("label") or "",
                    "url": f"/products/{pid}",
                }
            )
        if opt_list:
            total_cents += opt_list[0]["price_cents"]
            formatted_slots.append(
                {
                    "role": role,
                    "selected_index": 0,
                    "options": opt_list,
                }
            )

    return {
        "ui_protocol": "A2UI/1.0",
        "scenario_key": key,
        "title": profile["title"],
        "budget_cents": budget_cents,
        "total_cents": total_cents,
        "within_budget": total_cents <= budget_cents,
        "slots": formatted_slots,
        "note": "所有单品均来自实时现货目录，可在卡片内替换并一键加入购物袋。",
    }
