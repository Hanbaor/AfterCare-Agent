"""Resolve references against the last displayed catalogue, separately from product focus."""

import re

from .conversation import chinese_number


def candidates(st):
    if st.get("active_products") is not None:
        return st["active_products"]
    facts = st.get("evidence", {})
    for name in ("compare_products", "search_products", "get_product"):
        value = facts.get(name, {})
        if value.get("ok") and value.get("data"):
            data = value["data"]
            return data.get("items") or ([data] if data.get("id") else [])
    return []


def references(text, items, focus=None):
    explicit = list(
        dict.fromkeys(int(v) for v in re.findall(r"商品\s*(\d{1,12})", text))
    )
    if explicit:
        return explicit
    named = [p["id"] for p in items if p.get("name") and p["name"] in text]
    if named:
        return list(dict.fromkeys(named))
    if re.search(r"前[两2]款|前[两2]个", text):
        return [p["id"] for p in items[:2]]
    numbers = []
    for match in re.finditer(
        r"第([一二三四五六七八九十0-9]{1,2})(?![0-9])(?:个|款|件)?", text
    ):
        if re.search(r"(?:不是|不看|不选|不要)\s*$", text[: match.start()]):
            continue
        index = chinese_number(match.group(1)) - 1
        if not 0 <= index < len(items):
            return []
        if items[index]["id"] not in numbers:
            numbers.append(items[index]["id"])
    if numbers:
        return numbers
    if len(items) == 2 and re.search(r"这[两2]款|这[两2]个", text):
        return [p["id"] for p in items]
    if re.search(r"这[款个件]|那[款个件]|它|刚才那款|刚才那个", text):
        if focus and focus.get("id"):
            return [focus["id"]]
        if len(items) == 1:
            return [items[0]["id"]]
    if len(items) == 1 and re.search(r"加入|放入", text):
        return [items[0]["id"]]
    return []


def color_hint(text):
    # A colour family is only a query; matching still uses merchant SKU attributes.
    found = re.search(r"透明|[白黑灰银红蓝绿黄紫棕粉橙]色", text)
    if found:
        return found.group().removesuffix("色")
    found = re.search(r"([白黑灰银红蓝绿黄紫棕粉橙])的", text)
    return found.group(1) if found else ""


def matching_variants(variants, hint):
    if not hint:
        return variants
    direct = [v for v in variants if v["label"] == hint]
    if direct:
        return direct
    color = color_hint(hint) or (
        hint if hint in "白黑灰银红蓝绿黄紫棕粉橙" or hint == "透明" else ""
    )
    if color:
        return [
            v
            for v in variants
            if any(
                a.get("key") == "颜色" and color in a.get("value", "")
                for a in v.get("attributes", [])
            )
        ]
    return []


def addition_request(text):
    if re.search(r"(?:不要|不用|不想|别|取消|先不).{0,8}(?:加|放|买|要|来|拿)", text):
        return False
    if re.search(r"怎么|如何|能不能|可以吗|[？?]", text):
        return False
    return bool(
        re.search(r"(?:加|放入|加入).{0,8}购物车", text)
        or re.search(
            r"(?:那就|那|就)?(?:买|要|加上|加|拿|来)(?:这个|这款|那个|那款|它)", text
        )
        or re.fullmatch(
            r"(?:那就|那|就)?(?:要|来|拿)[一二两三四五六七八九十0-9]{1,2}(?:个|件|只)(?:吧)?[。！!\s]*",
            text,
        )
    )


def requested_quantity(text):
    match = re.search(
        r"(?<![第一二两三四五六七八九十0-9])([一二两三四五六七八九十0-9]{1,2})\s*(?:件|个|只)",
        text,
    )
    return chinese_number(match.group(1)) if match else 1
