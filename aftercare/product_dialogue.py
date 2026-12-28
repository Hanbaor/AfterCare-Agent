"""Product follow-ups use live merchant facts and preserve the displayed selection order."""

import re

from .db import db, emit
from .product_context import (
    candidates,
    references,
    color_hint,
    matching_variants,
    addition_request,
)


def question(text, previous=None):
    previous = previous or {}
    color = color_hint(text)
    result = {"kind": "", "variant": color}
    if re.search(r"品牌|什么牌子|哪个牌子", text):
        result["kind"] = "brand"
    elif re.search(r"多少钱|价格|售价|价钱|贵不贵", text):
        result["kind"] = "price"
    elif color or re.search(r"颜色|配色", text):
        result["kind"] = "color"
    elif re.search(r"库存|有货|现货|缺货|还有吗", text):
        result["kind"] = "stock"
    elif re.search(
        r"规格|参数|尺寸|大小|材质|重量|多重|重吗|连接|接口|无线|蓝牙|续航|电池|兼容|适合|支持|性能|功能|怎么样",
        text,
    ):
        result["kind"] = "specs"
        result["asked"] = text
    elif re.fullmatch(
        r"(?:那|嗯|看看|看|选|就|换)?(?:一下)?第[一二三四五六七八九十1-9]{1,2}(?:款|个|件)?(?:呢|吧|怎么样)?[。？！?!\s]*",
        text,
    ):
        return previous or {"kind": "summary", "variant": ""}
    if (
        result["kind"] in {"price", "stock"}
        and not color
        and not re.search(r"全部|所有|其他", text)
    ):
        result["variant"] = previous.get("variant", "")
    return result if result["kind"] else None


def answer(product, q):
    name = product["name"]
    variants = product["variants"]
    hint = q.get("variant", "")
    chosen = matching_variants(variants, hint) if hint else variants
    kind = q["kind"]
    if kind == "brand":
        return (
            f"{name}，商城登记的品牌是「{product['brand']}」。"
            if product.get("brand")
            else f"{name} 的商品资料还没有提供品牌信息，我不能确认品牌。"
        )
    if kind in {"price", "stock", "color"}:
        if not chosen and not variants:
            return f"{name} 还没有可核对的规格资料，暂时不能确认价格和库存。"
        if not chosen:
            available_labels = "、".join(v["label"] for v in variants) or "尚未提供"
            return f"{name} 的目录暂未列出你问的“{hint}”规格；目前列出的规格是：{available_labels}。"
        if len(chosen) == 1:
            v = chosen[0]
            stock = "目前有货" if v["stock"] > 0 else "目前暂时缺货"
            return (
                f"{name} 的「{v['label']}」是 ¥{v['price_cents'] / 100:.2f}，{stock}。"
            )
        rows = [
            f"{v['label']}：¥{v['price_cents'] / 100:.2f}，"
            + (f"当前有货（{v['stock']} 件）" if v["stock"] else "暂时缺货")
            for v in chosen
        ]
        return f"{name}，我刚查到的规格是：\n\n" + "\n".join("- " + row for row in rows)
    specs = product.get("specifications", [])
    if kind == "specs":
        asked = q.get("asked", "")
        relevant = [v for v in specs if v["name"] in asked]
        if relevant:
            return (
                name
                + "："
                + "；".join(v["name"] + "为" + v["value"] for v in relevant)
                + "。"
            )
        if re.search(r"规格|参数", asked):
            rows = [v["name"] + "：" + v["value"] for v in specs]
            rows += ["可选规格：" + "、".join(v["label"] for v in variants)]
            return (
                name
                + "，商城目前提供的信息：\n\n"
                + "\n".join("- " + row for row in rows)
                + "。"
            )
        return f"{name} 的商城资料还没有提供能回答这个问题的参数，因此暂时不能确认。需要的话，我可以把这件商品和你的问题一起转给人工核实。"
    available = [v for v in variants if v["stock"] > 0]
    if not available:
        return f"{name} 当前列出的规格都暂时缺货。你可以看看其他款式。"
    return (
        f"这款是 {name}，目前有货的规格为 "
        + "、".join(v["label"] for v in available)
        + f"，¥{min(v['price_cents'] for v in available) / 100:.2f} 起。想了解颜色、价格，还是具体参数？"
    )


async def handle(job, st, s, read_tool):
    text = st["goal"].strip()
    if job.get("customer_intent"):
        return None
    if st.get("topic") not in {"shopping", "cart"}:
        return None
    if re.search(
        r"退货|退款|维修|换货|工单|售后|政策|条款|规则|质保|保修|客服|商家|店铺|运费|包邮|发货|配送|自提|导航|路线|高德|地址|门店|营业时间|距离|天气|湿度|发票|订单|物流|投诉|购物车|对比|比较|区别|差异",
        text,
    ) or addition_request(text):
        return None
    if re.search(
        r"换成|改看|换看|换买|还是看|想买|推荐|选购|预算|便宜一点|便宜点|不看|不想|不要",
        text,
    ):
        return None
    items = candidates(st)
    focus = st.get("focused_product")
    ids = references(text, items, focus)
    q = question(text, st.get("product_question") if focus else None)
    if not q:
        return None
    # An unqualified new family query belongs to catalogue search, not the previous item.
    from .conversation import FAMILIES

    family = next((f for f in FAMILIES if f in text), None)
    if family and not ids and (not focus or family not in focus.get("name", "")):
        return None
    if (
        not ids
        and focus
        and not re.search(r"第[一二三四五六七八九十1-9]|这些|那几款|这几款", text)
    ):
        ids = [focus["id"]]
    if (
        not ids
        and len(items) == 1
        and not re.search(r"第[二三四五六七八九十2-9]", text)
    ):
        ids = [items[0]["id"]]
    if len(ids) != 1:
        return {
            "item_handled": True,
            "reply": "你想问列表里的哪一款？可以说“第一款”，也可以点商品卡上的“问此商品”，我再按那一款核对。",
        }
    current = st.get("observed", {}).get("get_product", {})
    value = (
        current
        if current.get("ok") and current["data"]["id"] == ids[0]
        else await read_tool("get_product", {"product_id": ids[0]})
    )
    fresh = {"get_product": value}
    if value.get("ok"):
        p = value["data"]
        focus = {"id": p["id"], "name": p["name"]}
        reply = answer(p, q)
        with db() as c:
            emit(
                c,
                s,
                "conversation_mode",
                {"topic": "shopping", "product": focus},
                job["chat"],
            )
    else:
        reply = value.get("error", {}).get(
            "message", "暂时没有查到这件商品，请稍后重试。"
        )
        focus = None
    return {
        "item_handled": True,
        "topic": "shopping",
        "selection_released": True,
        "focused_product": focus,
        "product_question": q if focus else {},
        "cart_pending": {},
        "observed": fresh,
        "evidence": {**st.get("evidence", {}), **fresh},
        "tools_used": 1,
        "reply": reply,
    }
