"""Conversation topic hints, not product facts or transaction authority."""

import re

FAMILIES = (
    "电吉他",
    "民谣吉他",
    "古典吉他",
    "电贝斯",
    "数码钢琴",
    "舞台电钢",
    "编曲键盘",
    "MIDI键盘",
    "电子鼓",
    "监听耳机",
    "录音接口",
    "电容麦",
    "动圈麦",
    "吉他",
    "贝斯",
    "电钢琴",
    "钢琴",
    "合成器",
    "键盘",
    "小提琴",
    "电鼓",
    "声卡",
    "耳机",
    "效果器",
    "琴弦",
    "变调夹",
    "调音器",
    "背带",
    "松香",
    "鼓棒",
    "音频线",
    "大提琴",
    "中提琴",
    "爵士鼓",
    "军鼓",
    "镲片",
    "话筒",
    "麦克风",
    "音频接口",
    "监听",
    "琴包",
    "吉他架",
    "尤克里里",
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


def chinese_number(raw):
    if raw.isdecimal():
        return int(raw)
    digits = {
        "零": 0,
        "一": 1,
        "二": 2,
        "两": 2,
        "三": 3,
        "四": 4,
        "五": 5,
        "六": 6,
        "七": 7,
        "八": 8,
        "九": 9,
    }
    units = {"十": 10, "百": 100, "千": 1000, "万": 10000}
    result, current = 0, 0
    for char in raw:
        if char in digits:
            current = digits[char]
        elif char in units:
            result += (current or 1) * units[char]
            current = 0
        else:
            return None
    return result + current


def shopping_request(text, previous=None):
    previous = previous or {}
    text = text.strip()
    correction = re.search(r"(?:改看|换成|换看|还是看|改买|换买)([^，,。！？?]+)", text)
    if correction:
        text = "想买" + correction.group(1).removesuffix("吧")
    mentions = list(re.finditer("|".join(FAMILIES), text))

    def denied(match):
        prefix = text[max(0, match.start() - 10) : match.start()]
        return bool(
            re.search(
                r"(?:不要|不想买|不买|别推荐|不是|不看)(?:再|那个|这个|的)?$", prefix
            )
        )

    positive = [m.group() for m in mentions if not denied(m)]
    family = positive[-1] if positive else None
    declined = bool(mentions and not positive) or bool(
        re.search(r"(?:不想|不要|不用|别)(?:再)?(?:买|看|选)", text)
        and not re.search(r"[,，]|但是|不过", text)
    )
    if declined:
        return {
            "keyword": "",
            "max_price_cents": previous.get("max_price_cents"),
            "usage": previous.get("usage", ""),
            "browse": False,
            "declined": True,
        }

    # Never hijack multi-intent (shopping + policy/shipping/orders/trials), multi-gear pairing,
    # or consultative acoustic/signal-chain questions with the single-keyword deterministic shortcut.
    if re.search(
        r"退货|退款|换货|维修|工单|售后|政策|条款|规则|质保|保修|运费|包邮|发货|配送|自提|导航|路线|高德|地址|门店|营业时间|距离|天气|湿度|发票|投诉|转人工|订单|物流|购物车|购买记录|购买历史|已购|买过|试音|预约",
        text,
    ):
        return None
    if re.search(r"客服|商家|店铺|入驻|授权|权限", text) and not re.search(r"想买|推荐|选购", text):
        return None
    if len(set(positive)) >= 2:
        return None
    if re.search(
        r"配什么|还需要配|搭配|兼容|信号链|线材|48V|幻象电源|宿舍|卧室|录音棚|录人声|静音|对比|怎么选|区别|优缺点|舞台演出|乐队演出",
        text,
        re.IGNORECASE,
    ):
        return None
    broad = bool(
        re.search(
            r"(?:想|要|准备|打算)?买(?:个|点|些|一点|一些|点儿)?(?:东西|啥|什么)|随便(?:看看|逛逛|推荐|选)|不知道买|有什么(?:好物|好东西)|逛一逛|想逛逛",
            text,
        )
    )
    explicit = broad or bool(
        re.search(
            r"预算|推荐|选购|想买|要买|买个|买一|购买|有卖|卖.{1,40}(?:吗|么)|在售|商城有|店里有|你们有|什么价格|多少钱|便宜",
            text,
        )
    ) or bool(family and re.search(r"有没有|有.{0,20}(?:吗|么)|现货|货", text))
    follow = bool(
        previous
        and (
            family
            or re.search(
                r"这些|这个|那款|游戏|办公|预算|便宜|贵|以内|以下|块|元|有吗|有没有|哪款|送人|家用|看看",
                text,
            )
        )
    )
    if not (explicit or follow or family and re.search(r"游戏|电竞|办公", text)):
        return None
    keyword = "" if broad else family or previous.get("keyword", "")
    named = re.search(
        r"(?:有没有|有卖|想买|要买|买个|购买|推荐)(?:一[个件款]|个|件|款)?([^，,。！？?！]{1,60})",
        text,
    )
    named = named or re.search(
        r"^(.{1,60}?)(?:你们|你们商城|商城|店里)?(?:有吗|有卖吗|能买吗)[？?]?$", text
    )
    named = named or re.search(r"^有\s*(.{1,60}?)\s*吗[？?]?$", text)
    numeral = r"[0-9零一二两三四五六七八九十百千万]{1,8}"
    if (
        named
        and not broad
        and not re.search(
            r"什么|推荐|这些|这个|你们|商城|随便|东西|好物|合适|好用|哪款|怎么样|看看",
            named.group(1),
        )
    ):
        candidate = (
            named.group(1)
            .strip()
            .removesuffix("吗")
            .removesuffix("么")
            .removesuffix("吧")
        )
        candidate = re.sub(
            numeral + r"\s*(?:元|块)?(?:以内|以下|左右)的?", "", candidate
        ).strip()
        if (
            len(candidate) > 2
            and candidate.endswith("卖")
            and re.search(r"有(?:没有)?.+卖[吗么？?]?$", text)
        ):
            candidate = candidate[:-1]

        candidate = re.sub(
            r"^(?:一?个|一?款|一?件|一副|一把|一台|一套|一根|一些|点儿?|些|的)+", "", candidate
        )
        candidate = re.sub(
            r"(?:现货|有货|在售|入门级?|新手|进阶|专业级?|高性价比|性价比|便宜点?|好用的?|经典的?|的)", "", candidate
        ).strip()
        candidate = re.sub(
            r"(?:送人|送朋友|给朋友|给爸妈|给家人|自己用).*$", "", candidate
        ).strip()
        if candidate and not re.fullmatch(
            r"(?:的|一?下|点|些|给我|我|你|好|一些|一下子|好用的|合适的|普通的(?:就行了)?|便宜的|便宜一点的|性价比高的)",
            candidate,
        ):
            keyword = (
                family
                if family
                and candidate in {"游戏" + family, "电竞" + family, "办公" + family}
                else candidate
            )
    # A short category reply fills the previous question; changing category retains an explicit budget.
    budget = re.search(
        r"(?:预算|不超过|最多|别超过|不高于)\s*(" + numeral + r")", text
    ) or re.search(r"(" + numeral + r")\s*(?:元|块)?(?:以内|以下|左右)", text)
    cap = (
        chinese_number(budget.group(1)) * 100
        if budget
        else previous.get("max_price_cents")
    )
    if re.search(r"不限预算|预算不限|不限制价格|不看价格", text):
        cap = None
    usage = (
        "游戏"
        if re.search(r"游戏|电竞", text)
        else "办公"
        if "办公" in text
        else "送人"
        if re.search(r"送人|送礼|送朋友", text)
        else "家用"
        if "家用" in text
        else previous.get("usage", "")
    )
    return {
        "keyword": keyword[:80],
        "max_price_cents": cap,
        "usage": usage,
        "browse": broad
        or not keyword
        and bool(re.search(r"推荐|看看|逛|不知道", text)),
    }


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


def conditional_handoff(text):
    """"查不到再转人工" asks for a person only if the Agent actually cannot help."""
    return bool(
        re.search(
            r"(?:如果|要是|若是|万一|假如|查不到|查不了|读不到|办不了|做不到|不能办|处理不了|解决不了|无法|不行).{0,24}(?:再|就|才|的话|则).{0,10}(?:人工|客服)",
            text,
        )
    )


LOOKUP_READS = (
    "get_order",
    "get_order_service_status",
    "search_orders",
    "get_after_sales_application",
    "list_after_sales",
    "search_after_sales_records",
    "search_after_sales_policy",
)


def lookup_condition_unmet(goal, observed):
    """"查不到再转人工" no longer applies once this turn's lookup returned data."""
    if not re.search(r"查不到|查不了|查询不到|读不到", goal):
        return False
    if re.search(r"物流|快递|轨迹|包裹|送达", goal):
        return False
    return any(
        (observed.get(name) or {}).get("ok") and observed[name].get("data")
        for name in LOOKUP_READS
    )


def cannot_help(reply, goal):
    """Whether the reply admits it could not do what the customer asked.

    Order-status replies always carry a note that courier tracking is not connected; that
    note only counts as a refusal when the customer actually asked about delivery.
    """
    asked_delivery = re.search(r"物流|快递|轨迹|包裹|送达", goal)
    sentences = [
        s
        for s in re.split(r"[。！？\n]", reply)
        if asked_delivery or not re.search(r"快递|物流|轨迹|包裹", s)
    ]
    return bool(
        re.search(
            r"无法|不支持|未接入|暂不支持|没有接入|查不到|未能|办不了|做不到",
            "。".join(sentences),
        )
    )


def claims_handoff(reply):
    """Wording that tells the customer a person has already taken the case."""
    return bool(
        re.search(
            r"已(?:经)?(?:为你|为您|帮你|帮您)?(?:转接|转交|转给|登记给|提交给)(?:到)?(?:人工|客服)",
            reply,
        )
    )


def requests_handoff(text):
    if conditional_handoff(text):
        return False
    if re.search(
        r"^人工.*(?:进度|状态|多久|费用|服务时间|怎样|怎么)|^请问.{0,10}(?:人工|客服).*(?:几点|时间|费用|收费|流程|能做什么)|转人工了[吗没]",
        text,
    ):
        return False
    if declines_service(text):
        return False
    return bool(
        re.search(
            r"转人工|找(?:真人|人工)|人工客服|(?:请|让|找|需要).{0,5}人工.{0,5}(?:核实|核查|处理|帮忙|跟进)|交给客服|(?:帮我|麻烦).{0,5}(?:联系|找).{0,3}客服|^(?:麻烦)?人工(?:帮我)?(?:核实|核查|处理|跟进)",
            text,
        )
    )
