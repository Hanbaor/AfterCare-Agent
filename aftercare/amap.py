"""Amap (Gaode) Web Service & MCP helper for CC Shop store pickup navigation, address autocomplete, ETA, and humidity weather."""

import logging
import math
import os
import threading
import time
import urllib.parse
from typing import Any

import httpx

logger = logging.getLogger(__name__)
AMAP_BASE = "https://restapi.amap.com"
_CACHE_LOCK = threading.Lock()
_CACHE: dict[tuple[Any, ...], tuple[float, Any]] = {}
_CACHE_MAX = 512
_CLIENT_LOCK = threading.Lock()
_HTTP_CLIENT: httpx.Client | None = None


def _cache_get(key: tuple[Any, ...]) -> tuple[bool, Any]:
    now = time.monotonic()
    with _CACHE_LOCK:
        entry = _CACHE.get(key)
        if entry is None:
            return False, None
        expires_at, value = entry
        if expires_at <= now:
            _CACHE.pop(key, None)
            return False, None
        return True, value


def _cache_set(key: tuple[Any, ...], value: Any, ttl_seconds: float) -> Any:
    expires_at = time.monotonic() + ttl_seconds
    with _CACHE_LOCK:
        if len(_CACHE) >= _CACHE_MAX:
            now = time.monotonic()
            expired = [k for k, (exp, _) in _CACHE.items() if exp <= now]
            for k in expired:
                _CACHE.pop(k, None)
            while len(_CACHE) >= _CACHE_MAX:
                _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = (expires_at, value)
    return value


def clear_cache() -> None:
    """Clear in-memory Amap response cache (primarily for tests)."""
    with _CACHE_LOCK:
        _CACHE.clear()


def _http_client() -> httpx.Client:
    global _HTTP_CLIENT
    with _CLIENT_LOCK:
        if _HTTP_CLIENT is None or _HTTP_CLIENT.is_closed:
            _HTTP_CLIENT = httpx.Client(base_url=AMAP_BASE, timeout=10.0, trust_env=False)
        return _HTTP_CLIENT

STORE_LOCATIONS: dict[str, dict[str, Any]] = {
    "cc_guitar_atelier": {
        "owner": "cc_guitar_atelier",
        "name": "木鸣吉他与贝斯工坊",
        "city": "上海市",
        "adcode": "310104",
        "address": "上海市徐汇区衡山路199号1层体验馆",
        "location": "121.4488,31.2015",
        "hours": "10:00–21:00（每日）",
        "phone": "021-6433-8201",
    },
    "cc_synth_studio": {
        "owner": "cc_synth_studio",
        "name": "脉冲合成器与键盘实验室",
        "city": "杭州市",
        "adcode": "330106",
        "address": "杭州市西湖区天目山路398号音乐空间",
        "location": "120.1182,30.2683",
        "hours": "10:30–20:30（每日）",
        "phone": "0571-8799-8202",
    },
    "cc_pro_audio": {
        "owner": "cc_pro_audio",
        "name": "声场录音与效果器工作室",
        "city": "广州市",
        "adcode": "440106",
        "address": "广州市天河区体育西路103号维多利广场5F",
        "location": "113.3212,23.1325",
        "hours": "10:00–21:00（每日）",
        "phone": "020-3888-8203",
    },
    "cc_orchestra_care": {
        "owner": "cc_orchestra_care",
        "name": "爱乐管弦与古典乐器行",
        "city": "苏州市",
        "adcode": "320508",
        "address": "苏州市姑苏区人民路1088号爱乐琴行",
        "location": "120.6196,31.3065",
        "hours": "09:30–20:00（每日）",
        "phone": "0512-6522-8204",
    },
    "cc_drum_percussion": {
        "owner": "cc_drum_percussion",
        "name": "节拍鼓房与打击乐专营",
        "city": "上海市",
        "adcode": "310106",
        "address": "上海市静安区愚园路68号排练体验区",
        "location": "121.4436,31.2248",
        "hours": "11:00–21:30（每日）",
        "phone": "021-6248-8205",
    },
    "cc_gear_supply": {
        "owner": "cc_gear_supply",
        "name": "弦音配件与养护补给站",
        "city": "深圳市",
        "adcode": "440305",
        "address": "深圳市南山区科苑南路2888号深圳湾音乐补给站",
        "location": "113.9498,22.5214",
        "hours": "10:00–21:00（每日）",
        "phone": "0755-8666-8206",
    },
}

DEFAULT_STORE_LOC = STORE_LOCATIONS["cc_guitar_atelier"]


PLACEHOLDER_ADDRS = {
    "用户", "买家", "顾客", "收货地", "收货地址", "目的地", "起点", "出发地",
    "本地", "全国", "未知", "默认", "地址", "城市", "user", "destination", "origin",
}


def _is_placeholder_addr(text: str) -> bool:
    t = (text or "").strip().lower()
    return len(t) < 2 or t in PLACEHOLDER_ADDRS or t.endswith("用户") or t in {"我的位置", "当前位置"}


def amap_key() -> str:
    return (os.getenv("AMAP_API_KEY") or "").strip()


def build_nav_url(
    dest_location: str,
    dest_name: str,
    *,
    origin_location: str = "",
    origin_name: str = "我的位置",
    mode: str = "car",
) -> str:
    """Official Amap URI deep link (opens Amap App on mobile or web map on desktop)."""
    nav_mode = {"driving": "car", "transit": "bus", "walking": "walk"}.get(mode, mode)
    params = {
        "to": f"{dest_location},{dest_name}",
        "mode": nav_mode,
        "policy": "1",
        "src": "ccshop",
        "coordinate": "gaode",
        "callnative": "1",
    }
    if origin_location:
        params["from"] = f"{origin_location},{origin_name}"
    return "https://uri.amap.com/navigation?" + urllib.parse.urlencode(params)


def store_location_info(
    owner: str | None = None,
    name: str | None = None,
    *,
    db_row: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve store pickup metadata, preferring persisted merchant_store pickup_* columns when set."""
    if db_row and (db_row.get("pickup_address") or db_row.get("pickup_location")):
        loc_coord = str(db_row.get("pickup_location") or "").strip()
        store_name = str(db_row.get("name") or name or "合作乐器行")
        return {
            "owner": str(db_row.get("owner") or owner or ""),
            "name": store_name,
            "city": str(db_row.get("pickup_city") or ""),
            "adcode": "",
            "address": str(db_row.get("pickup_address") or ""),
            "location": loc_coord,
            "hours": str(db_row.get("pickup_hours") or "10:00–21:00"),
            "phone": str(db_row.get("pickup_phone") or ""),
            "location_verified": bool(loc_coord),
            "amap_nav_url": build_nav_url(loc_coord, store_name) if loc_coord else "",
        }
    loc = None
    if owner and owner in STORE_LOCATIONS:
        loc = STORE_LOCATIONS[owner]
    elif name:
        q = name.strip()
        for info in STORE_LOCATIONS.values():
            if q in info["name"] or info["name"] in q or q in info["owner"]:
                loc = info
                break
    if loc is None:
        return {
            "owner": owner or "",
            "name": name or "合作乐器行",
            "city": "",
            "adcode": "",
            "address": "",
            "location": "",
            "hours": "",
            "phone": "",
            "location_verified": False,
            "amap_nav_url": "",
        }
    return {
        **loc,
        "location_verified": True,
        "amap_nav_url": build_nav_url(loc["location"], loc["name"]),
    }


def all_db_store_locations() -> list[dict[str, Any]]:
    """Load pickup locations from approved merchant_store rows, falling back to STORE_LOCATIONS."""
    try:
        from .db import db
        with db() as conn:
            rows = conn.execute(
                """SELECT s.owner, s.name,
                          COALESCE(s.pickup_address,'') AS pickup_address,
                          COALESCE(s.pickup_city,'') AS pickup_city,
                          COALESCE(s.pickup_location,'') AS pickup_location,
                          COALESCE(s.pickup_hours,'') AS pickup_hours,
                          COALESCE(s.pickup_phone,'') AS pickup_phone
                   FROM merchant_store s JOIN account a ON a.name=s.owner
                   WHERE s.shop='mall' AND s.status='APPROVED' AND a.active
                   ORDER BY s.created ASC"""
            ).fetchall()
        out = []
        for r in rows:
            info = store_location_info(r["owner"], r["name"], db_row=r)
            if info.get("location_verified") or info.get("address"):
                out.append(info)
        if out:
            return out
    except (OSError, RuntimeError, ValueError) as exc:
        logger.warning('failed to read db store locations: %s', exc)
    return [store_location_info(owner) for owner in STORE_LOCATIONS]

def _amap_get(path: str, params: dict[str, Any], *, ttl_seconds: float = 0.0) -> dict[str, Any]:
    key = amap_key()
    if not key:
        return {"status": "0", "info": "AMAP_API_KEY not configured"}
    cache_key = ("get", path, tuple(sorted((k, str(v)) for k, v in params.items())))
    if ttl_seconds > 0:
        hit, cached = _cache_get(cache_key)
        if hit:
            return cached
    try:
        resp = _http_client().get(path, params={**params, "key": key})
        resp.raise_for_status()
        data = resp.json()
        if ttl_seconds > 0 and data.get("status") == "1":
            _cache_set(cache_key, data, ttl_seconds)
        return data
    except Exception as exc:
        return {"status": "0", "info": str(exc)}


def suggest_addresses(keywords: str, city: str = "") -> list[dict[str, Any]]:
    kw = (keywords or "").strip()
    if len(kw) < 2:
        return []
    params: dict[str, Any] = {"keywords": kw, "datatype": "all"}
    if city.strip():
        params["city"] = city.strip()
    data = _amap_get("/v3/assistant/inputtips", params, ttl_seconds=1800)
    if data.get("status") != "1":
        return []
    results = []
    for tip in data.get("tips") or []:
        name = str(tip.get("name") or "").strip()
        if not name:
            continue
        district = str(tip.get("district") or "").strip()
        addr = tip.get("address")
        addr_str = str(addr).strip() if isinstance(addr, str) else ""
        loc = tip.get("location")
        loc_str = str(loc).strip() if isinstance(loc, str) else ""
        full = "".join(p for p in (district, addr_str if addr_str and addr_str != name else "", name) if p)
        results.append(
            {
                "name": name,
                "district": district,
                "address": addr_str,
                "full_address": full,
                "location": loc_str,
                "adcode": str(tip.get("adcode") or ""),
            }
        )
        if len(results) >= 8:
            break
    return results


def geocode_address(address: str, city: str = "") -> dict[str, Any] | None:
    addr = (address or "").strip()
    if not addr:
        return None
    params: dict[str, Any] = {"address": addr}
    if city.strip():
        params["city"] = city.strip()
    data = _amap_get("/v3/geocode/geo", params, ttl_seconds=1800)
    if data.get("status") != "1" or not data.get("geocodes"):
        # Fallback to inputtips for POI landmark names (e.g. 静安寺 / 环贸iapm)
        tips = suggest_addresses(addr, city)
        for t in tips:
            if t.get("location") and "," in t["location"]:
                return {
                    "formatted_address": t["full_address"],
                    "province": "",
                    "city": city or t["district"],
                    "district": t["district"],
                    "location": t["location"],
                    "adcode": t["adcode"],
                }
        return None
    g = data["geocodes"][0]
    city_val = g.get("city")
    if isinstance(city_val, list):
        city_val = g.get("province") or ""
    level = str(g.get("level") or "")
    loc = str(g.get("location") or "")
    district_val = g.get("district")
    if isinstance(district_val, list):
        district_val = ""
    # If geocode only resolved to coarse city/district centroid, refine with street/POI tips
    if level in ("省", "市", "区县", "") and len(addr) >= 6:
        tips = suggest_addresses(addr, str(city_val or city or ""))
        for t in tips:
            if t.get("location") and "," in t["location"]:
                loc = t["location"]
                if not district_val and t.get("district"):
                    district_val = t["district"]
                break
    return {
        "formatted_address": str(g.get("formatted_address") or addr),
        "province": str(g.get("province") or ""),
        "city": str(city_val or g.get("province") or ""),
        "district": str(district_val or ""),
        "location": loc,
        "adcode": str(g.get("adcode") or ""),
    }


def _is_coord(value: str) -> bool:
    parts = value.split(",")
    if len(parts) != 2:
        return False
    try:
        float(parts[0])
        float(parts[1])
        return True
    except ValueError:
        return False


def haversine_km(loc1: str, loc2: str) -> float:
    lon1, lat1 = (float(x) for x in loc1.split(","))
    lon2, lat2 = (float(x) for x in loc2.split(","))
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 1)


def query_weather(city_or_address: str, adcode: str = "") -> dict[str, Any] | None:
    code = adcode.strip()
    if not code:
        geo = geocode_address(city_or_address)
        code = (geo or {}).get("adcode") or city_or_address.strip()
    if not code:
        return None
    data = _amap_get("/v3/weather/weatherInfo", {"city": code, "extensions": "base"}, ttl_seconds=600)
    if data.get("status") != "1" or not data.get("lives"):
        return None
    live = data["lives"][0]
    hum_raw = str(live.get("humidity") or "").strip()
    try:
        hum_val = int(float(hum_raw))
    except ValueError:
        hum_val = None
    care_tip = ""
    if hum_val is not None:
        if hum_val < 38:
            care_tip = f"当地空气湿度偏低（{hum_val}%），实木单板吉他/提琴建议配备 45%–50% 双向恒湿包，收货后先静置 2 小时再开箱调音。"
        elif hum_val > 72:
            care_tip = f"当地空气湿度偏高（{hum_val}%），建议将乐器存放在干燥琴箱内并放置防潮干燥剂。"
        else:
            care_tip = f"当地空气湿度适中（{hum_val}%），适宜乐器常规保存与演奏。"
    return {
        "province": str(live.get("province") or ""),
        "city": str(live.get("city") or ""),
        "weather": str(live.get("weather") or ""),
        "temperature_c": str(live.get("temperature") or ""),
        "humidity_pct": hum_val,
        "wind": f"{live.get('winddirection', '')}风 {live.get('windpower', '')}级".strip(),
        "care_tip": care_tip,
    }


def plan_route(
    origin_text: str,
    dest_info: dict[str, Any],
    mode: str = "driving",
) -> dict[str, Any]:
    origin_text = (origin_text or "").strip()
    dest_loc = (dest_info.get("location") or "").strip()
    dest_name = dest_info.get("name") or "合作乐器行"
    if not _is_coord(dest_loc):
        return {
            "ok": False,
            "error": f"店铺「{dest_name}」暂未登记高德自提坐标，请先通过工单联系该乐器行确认自提地址。",
            "store": dest_info,
            "amap_nav_url": "",
        }
    if _is_placeholder_addr(origin_text):
        return {"ok": False, "error": "请先提供具体的出发城市或地标地址（如上海静安寺），我再为你规划高德路线。", "store": dest_info, "amap_nav_url": build_nav_url(dest_loc, dest_name, mode=mode)}
    dest_city = dest_info.get("city") or "上海市"

    if _is_coord(origin_text):
        orig_loc = origin_text
        orig_city = dest_city
        orig_label = "起点"
    else:
        geo = geocode_address(origin_text, dest_city) or geocode_address(origin_text)
        if not geo or not geo.get("location"):
            return {
                "ok": False,
                "error": f"未能识别起点地址「{origin_text}」，请补充城市或标志性建筑名。",
                "store": dest_info,
                "amap_nav_url": build_nav_url(dest_loc, dest_name, mode=mode),
            }
        orig_loc = geo["location"]
        orig_city = geo.get("city") or dest_city
        orig_label = geo.get("formatted_address") or origin_text

    nav_url = build_nav_url(
        dest_loc, dest_name, origin_location=orig_loc, origin_name=orig_label[:20], mode=mode
    )

    if mode == "transit":
        data = _amap_get(
            "/v3/direction/transit/integrated",
            {"origin": orig_loc, "destination": dest_loc, "city": orig_city, "cityd": dest_city},
            ttl_seconds=600,
        )
        transits = (data.get("route") or {}).get("transits") or []
        if data.get("status") == "1" and transits:
            best = transits[0]
            dist_km = round(float(best.get("distance") or 0) / 1000, 1)
            dur_min = max(1, round(float(best.get("duration") or 0) / 60))
            cost = best.get("cost")
            lines = []
            for seg in best.get("segments") or []:
                bus = seg.get("bus") or {}
                for bl in bus.get("buslines") or []:
                    if bl.get("name"):
                        dep = (bl.get("departure_stop") or {}).get("name", "")
                        arr = (bl.get("arrival_stop") or {}).get("name", "")
                        lines.append(f"{bl['name']}（{dep} → {arr}）" if dep and arr else bl["name"])
                        break
            return {
                "ok": True,
                "mode": "transit",
                "origin": orig_label,
                "destination": dest_info["address"],
                "store_name": dest_name,
                "store_hours": dest_info["hours"],
                "distance_km": dist_km,
                "duration_min": dur_min,
                "cost_yuan": float(cost) if isinstance(cost, (int, float, str)) and str(cost).replace(".", "", 1).isdigit() else None,
                "summary": " → ".join(lines[:4]) if lines else f"约 {dist_km} 公里，耗时约 {dur_min} 分钟",
                "amap_nav_url": nav_url,
            }
        # Fall back to driving if inter-city transit not available
        mode = "driving"

    if mode == "walking":
        data = _amap_get("/v3/direction/walking", {"origin": orig_loc, "destination": dest_loc}, ttl_seconds=600)
        paths = (data.get("route") or {}).get("paths") or []
        if data.get("status") == "1" and paths:
            p0 = paths[0]
            dist_km = round(float(p0.get("distance") or 0) / 1000, 1)
            dur_min = max(1, round(float(p0.get("duration") or 0) / 60))
            return {
                "ok": True,
                "mode": "walking",
                "origin": orig_label,
                "destination": dest_info["address"],
                "store_name": dest_name,
                "store_hours": dest_info["hours"],
                "distance_km": dist_km,
                "duration_min": dur_min,
                "summary": f"步行约 {dist_km} 公里，预计 {dur_min} 分钟",
                "amap_nav_url": nav_url,
            }

    # Driving route
    data = _amap_get(
        "/v3/direction/driving",
        {"origin": orig_loc, "destination": dest_loc, "extensions": "base"},
        ttl_seconds=600,
    )
    paths = (data.get("route") or {}).get("paths") or []
    if data.get("status") == "1" and paths:
        p0 = paths[0]
        dist_km = round(float(p0.get("distance") or 0) / 1000, 1)
        dur_min = max(1, round(float(p0.get("duration") or 0) / 60))
        return {
            "ok": True,
            "mode": "driving",
            "origin": orig_label,
            "destination": dest_info["address"],
            "store_name": dest_name,
            "store_hours": dest_info["hours"],
            "distance_km": dist_km,
            "duration_min": dur_min,
            "summary": f"驾车约 {dist_km} 公里，预计 {dur_min} 分钟",
            "amap_nav_url": nav_url,
        }

    # Safe fallback using straight-line distance
    km = haversine_km(orig_loc, dest_loc)
    return {
        "ok": True,
        "mode": mode,
        "origin": orig_label,
        "destination": dest_info["address"],
        "store_name": dest_name,
        "store_hours": dest_info["hours"],
        "distance_km": km,
        "duration_min": max(10, round(km * 2.2)),
        "summary": f"直线约 {km} 公里",
        "amap_nav_url": nav_url,
    }


def estimate_delivery_eta(destination_address: str, store_info: dict[str, Any] | None = None) -> dict[str, Any]:
    store = store_info if (store_info and _is_coord(str(store_info.get("location") or ""))) else DEFAULT_STORE_LOC
    if _is_placeholder_addr(destination_address):
        return {"ok": False, "error": "请先提供具体的收货城市或地址（如北京市朝阳区），我再为你测算高德距离、时效与当地湿度。"}
    geo = geocode_address(destination_address)
    if not geo or not geo.get("location"):
        return {
            "ok": False,
            "error": "未能解析收货地址坐标，仍可正常下单。",
            "origin_city": store["city"],
        }
    dist_km = haversine_km(store["location"], geo["location"])
    if dist_km <= 150:
        eta_text = "同城/周边 · 预计 1–2 天送达"
        days = "1–2 天"
    elif dist_km <= 900:
        eta_text = "跨省干线 · 预计 2–3 天送达"
        days = "2–3 天"
    elif dist_km <= 1800:
        eta_text = "远途干线 · 预计 2–4 天送达"
        days = "2–4 天"
    else:
        eta_text = "超长距干线 · 预计 3–5 天送达"
        days = "3–5 天"
    weather = query_weather(geo["formatted_address"], geo.get("adcode") or "")
    return {
        "ok": True,
        "origin_store": store["name"],
        "origin_city": store["city"],
        "destination": geo["formatted_address"],
        "destination_city": geo.get("city") or geo.get("province") or "",
        "destination_district": geo.get("district") or "",
        "distance_km": dist_km,
        "estimated_days": days,
        "eta_text": eta_text,
        "weather": weather,
    }
