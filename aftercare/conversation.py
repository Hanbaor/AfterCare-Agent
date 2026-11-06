"""Conversation topic hints, not product facts or transaction authority."""

import re

FAMILIES = (
    "鼠标",
    "键盘",
    "耳机",
    "音箱",
    "台灯",
    "书包",
    "充电器",
    "笔记本",
    "雨伞",
    "保温杯",
    "收纳盒",
    "毛毯",
)


def cancels_return(text):
    return bool(
        re.fullmatch(
            r"(?:我)?(?:又|现在|暂时|先)?(?:不想|不要|不|不需要|不用)(?:再)?退(?:货|了|货了)?[。！!？?\s]*",
            text.strip(),
        )
        or re.fullmatch(
            r"(?:取消|停止)(?:这次|本次)?退货(?:申请)?[。！!\s]*", text.strip()
        )
    )


def greeting(text):
    return bool(
        re.fullmatch(r"(?:你好|您好|嗨|hello|hi)[！!？?。\s]*", text.strip(), re.I)
    )


def shopping_request(text, previous=None):
    previous = previous or {}
    family = next((v for v in FAMILIES if v in text), None)
    explicit = bool(
        re.search(
            r"推荐|选购|想买|要买|买个|买一|购买|有卖|(?:有|卖).{1,60}(?:吗|么)|在售|有没有|商城有|店里有|你们有|什么价格|多少钱|便宜",
            text,
        )
    )
    follow = bool(
        previous
        and re.search(
            r"这些|这个|那款|游戏|办公|预算|便宜|贵|以内|以下|块|元|有吗|有没有|推荐|哪款",
            text,
        )
    )
    if re.search(
        r"退货|退款|换货|维修|工单|售后|订单|物流|购买记录|购买历史|已购|买过", text
    ) and not re.search(r"想买|推荐|选购", text):
        return None
    if not (explicit or follow or (family and re.search(r"游戏|电竞|办公", text))):
        return None
    keyword = family or previous.get("keyword", "")
    # Explicit names must be checked as supplied; do not silently replace a requested brand.
    named = re.search(
        r"(?:有没有|有卖|想买|要买|买个|购买|推荐)(?:一[个件款]|个|件|款)?([^，,。！？?！]{1,60})",
        text,
    )
    named = named or re.search(
        r"^(.{1,60}?)(?:你们|你们商城|商城|店里)?(?:有吗|有卖吗|能买吗)[？?]?$", text
    )
    named = named or re.search(r"^有\s*(.{1,60}?)\s*吗[？?]?$", text)
    if named and not re.search(r"什么|推荐|这些|这个|你们|商城", named.group(1)):
        candidate = named.group(1).strip().removesuffix("吗").removesuffix("么")
        candidate = re.sub(
            r"\d{1,6}\s*(?:元|块)?(?:以内|以下|左右)的?", "", candidate
        ).strip()
        keyword = (
            family
            if family
            and candidate in {"游戏" + family, "电竞" + family, "办公" + family}
            else candidate
        )
    budget = re.search(r"(?:预算|不超过|最多)\s*(\d{1,6})", text) or re.search(
        r"(\d{1,6})\s*(?:元|块)?(?:以内|以下|左右)", text
    )
    cap = (
        int(budget.group(1)) * 100
        if budget
        else (
            previous.get("max_price_cents")
            if not family or family == previous.get("keyword")
            else None
        )
    )
    usage = (
        "游戏"
        if re.search(r"游戏|电竞", text)
        else ("办公" if "办公" in text else previous.get("usage", ""))
    )
    return {"keyword": keyword[:80], "max_price_cents": cap, "usage": usage}


def product_reply(result, request):
    if not result.get("ok"):
        return "这次没能读取当前商店的商品目录，暂时不能确认哪些商品在售。你可以打开商城商品页，或稍后重新查询。"
    data = result["data"]
    items = data["items"]
    if not items:
        return (
            "本次查询没有找到可列出的在售规格"
            + ("（预算上限内）" if request.get("max_price_cents") else "")
            + "。可以换个商品名称或调整预算；这不等于所有渠道都没有。"
        )
    lines = []
    if request.get("usage") == "游戏":
        lines.append(
            "你要用于游戏，但当前商品目录缺少可核实的游戏性能参数，无法据此认定这些商品满足游戏需求，也不能编造品牌型号或性能推荐。"
        )
    lines.append("我查了商城当前在售规格，以下商品可以打开详情核对（按价格排序）：")
    for p in items:
        labels = "、".join(v["label"] for v in p["matching_variants"][:3])
        lines.append(
            f"- {p['name']}：¥{p['price_cents'] / 100:.2f} 起，可售规格 {labels}。"
        )
    if request.get("usage") != "游戏":
        lines.append("这些是当前可购买的候选，性能和用途只以商品实际维护的参数为准。")
    lines.append("价格与库存以选规格和结算时重新核对的结果为准。")
    return "\n\n".join(lines)


def declines_service(text):
    return bool(
        re.search(
            r"(?:不要|不用|不想|不需要|先不|不再|别).{0,6}(?:登记|申请|人工|客服|维修|换货|开票|发票|投诉|催单)|不(?:登记|申请|维修|换货|开票|投诉)",
            text,
        )
    )
