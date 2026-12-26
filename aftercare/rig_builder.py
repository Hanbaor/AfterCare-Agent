"""AI Instrument Rig / Bundle Builder (A2UI Declarative Shopping Card backed by live catalog)."""

from decimal import Decimal
import re

from .merchants import merchant_backend
from .product_images import cover_images

SCENARIO_PROFILES = {
    "recording": {
        "title": "家庭录音与人声/乐器录制套装",
        "slots": [
            {"role": "主乐器", "category": "吉他与贝斯", "keywords": ["民谣", "电箱", "吉他"], "share": 0.45},
            {"role": "录音接口 / 声卡", "category": "音频与效果器", "keywords": ["接口", "声卡", "Apollo", "Scarlett", "Babyface", "SSL"], "share": 0.28},
            {"role": "监听耳机 / 麦克风", "category": "音频与效果器", "keywords": ["监听", "耳机", "麦克风", "电容", "HD", "ATH", "DT", "TLM", "SM"], "share": 0.20},
            {"role": "必备配件", "category": "琴弦与配件", "keywords": ["琴弦", "线", "防喷", "支架", "调湿"], "share": 0.07},
        ],
    },
    "electric_guitar": {
        "title": "电吉他练习与演出套装",
        "slots": [
            {"role": "电吉他主机", "category": "吉他与贝斯", "keywords": ["电吉他", "Stratocaster", "Telecaster", "Les Paul", "PRS", "Ibanez", "SG"], "share": 0.60},
            {"role": "效果器 / 音色处理", "category": "音频与效果器", "keywords": ["效果器", "混响", "过载", "延迟", "BigSky", "Boss", "Line 6", "Strymon"], "share": 0.28},
            {"role": "配件与连接线", "category": "琴弦与配件", "keywords": ["琴弦", "音频线", "背带", "调音", "琴包"], "share": 0.12},
        ],
    },
    "synth_production": {
        "title": "编曲键盘与合成器工作站套装",
        "slots": [
            {"role": "合成器 / 键盘主力", "category": "键盘与合成器", "keywords": ["合成器", "电钢琴", "MIDI", "Minilogue", "Nord", "Moog", "Roland", "KORG"], "share": 0.55},
            {"role": "音频接口 / 监听", "category": "音频与效果器", "keywords": ["接口", "监听", "耳机", "声卡"], "share": 0.35},
            {"role": "连接线与配件", "category": "琴弦与配件", "keywords": ["线", "支架", "琴包"], "share": 0.10},
        ],
    },
    "acoustic_fingerstyle": {
        "title": "民谣指弹与弹唱入门/进阶套装",
        "slots": [
            {"role": "原声吉他", "category": "吉他与贝斯", "keywords": ["民谣", "古典", "Martin", "Taylor", "Yamaha", "Cordoba"], "share": 0.78},
            {"role": "录音 / 监听（选配）", "category": "音频与效果器", "keywords": ["麦克风", "耳机", "接口"], "share": 0.14},
            {"role": "养护与弹唱配件", "category": "琴弦与配件", "keywords": ["琴弦", "变调夹", "调湿", "护理", "琴包", "调音"], "share": 0.08},
        ],
    },
    "drums_orchestra": {
        "title": "打击乐 / 管弦排练套装",
        "slots": [
            {"role": "核心乐器", "category": "管弦与打击乐", "keywords": ["鼓", "提琴", "镲", "Roland", "Eastman", "Yamaha"], "share": 0.72},
            {"role": "监听与拾音", "category": "音频与效果器", "keywords": ["耳机", "监听", "麦克风"], "share": 0.20},
            {"role": "日常耗材配件", "category": "琴弦与配件", "keywords": ["松香", "琴包", "支架", "线"], "share": 0.08},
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
            "page": 1,
        },
    )
    return res.get("items") or []


def _item_cents(p: dict) -> int:
    return int(Decimal(str(p.get("price") or 0)) * 100)


def _match_score(p: dict, keywords: list[str], target_cents: int) -> tuple[int, int, int]:
    name = (p.get("name") or "").lower()
    kw_hit = min(2, sum(1 for k in keywords if k.lower() in name))
    price = _item_cents(p)
    over = 1 if price > int(target_cents * 1.2) else 0
    diff = abs(price - target_cents)
    return (over, -kw_hit, diff)


def build_rig(budget_yuan: int, scenario: str = "", style: str = "") -> dict:
    """Assemble a real, in-stock multi-slot instrument rig within budget_yuan."""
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
        pool = [p for p in cat_cache[cat] if p["id"] not in used_ids and _item_cents(p) > 0]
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

    # Fetch first available SKU for each option so 1-click "Add All to Bag" works directly!
    sku_map: dict[int, dict] = {}
    if all_pids:
        from .db import db as _unused  # noqa: F401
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
        "note": "所有推荐单品均来自 CC Shop 实时现货目录，可在卡片内自由替换单件并一键加入购物袋。",
    }
