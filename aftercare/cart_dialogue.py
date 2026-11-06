"""Cart language routing; mutations require a concrete, persisted customer command."""

import re
from .db import db
from .contracts import BusinessError
from .conversation import FAMILIES
from . import cart_commands

NUMBERS = {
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
    "十": 10,
}


def number(raw):
    return int(raw) if raw.isdecimal() else NUMBERS.get(raw)


def intent(text, context=False):
    anchored = "购物车" in text or context
    if not anchored:
        return None
    verbs = r"移出|移除|删掉|删除|删了|去掉|清空|拿掉|减掉|改成|改为|改到|改一下|减少|增加|减一|加一|只留|只要|留一|留两"
    if re.search(
        r"(?:别|不要|不用|先不|暂时不|不准|不许).{0,5}(?:" + verbs + r")", text
    ):
        return {"mode": "cancel"}
    if re.search(
        r"(?:怎么|如何|能不能|能否|可不可以).{0,12}(?:"
        + verbs
        + r")|(?:删除|清空|移除).{0,8}(?:吗|么|[？?])",
        text,
    ):
        return {"mode": "explain"}
    if re.search(r"清空|全(?:部)?(?:都)?(?:删|移除|不要)|都(?:删掉|移除|拿掉)", text):
        return {"mode": "clear"}
    qty = re.search(
        r"(?:改成|改为|改到|只留|只要|留|调整到)\s*([0-9]{1,3}|[一二两三四五六七八九十])\s*(?:件|个)?",
        text,
    )
    if qty:
        return {"mode": "set", "quantity": number(qty.group(1))}
    delta = re.search(
        r"(减少|增加|减掉|减|加)\s*([0-9]{1,3}|[一二两三四五六七八九十])\s*(?:件|个)",
        text,
    )
    if delta and not re.search(r"加入|加到", text):
        return {
            "mode": "delta",
            "quantity": number(delta.group(2))
            * (-1 if delta.group(1).startswith("减") else 1),
        }
    if re.search(r"移出|移除|删掉|删除|删了|去掉|拿掉", text):
        return {"mode": "remove"}
    return None


def targets(text, lines):
    # An explicit unrelated object must never fall through to the sole cart item.
    explicit = re.search(
        r"(?:把|将)[“\"「]?(.+?)[”\"」]?(?:从购物车|从车里|给我|移出|移除|删掉|删除|去掉|拿掉|改成|改为|改到)",
        text,
    )
    requested = explicit.group(1).strip(" 的，,") if explicit else ""
    deictic = r"^(?:刚才|刚刚|上面|前面)?(?:的)?(?:这|那)?(?:个|件|款|一个)?(?:商品|东西|它|这个|那个)?$"
    exact = [l for l in lines if l["sku"] in text or l["name"] in text]
    family = next((f for f in FAMILIES if f in text), None)
    matches = exact or ([l for l in lines if family in l["name"]] if family else [])
    if not matches and requested and not re.fullmatch(deictic, requested):
        matches = [
            l
            for l in lines
            if requested in l["name"] or requested in (l.get("variant_label") or "")
        ]
        if not matches:
            return []
    if not matches and not family:
        matches = lines
    # Qualifiers narrow matching names, not all cart products.
    qualified = [
        l for l in matches if l.get("variant_label") and l["variant_label"] in text
    ]
    if qualified:
        return qualified
    ordinal = re.search(r"第([一二三四五六七八九1-9])(?:个|件|款|种)", text)
    if ordinal:
        n = number(ordinal.group(1))
        return [lines[n - 1]] if n and n <= len(lines) else []
    return matches


def receipt_reply(data):
    if data.get("state") != "APPLIED":
        return "这次购物车操作还没有取得确认回执，我会保留原操作编号。请稍后查询原操作，避免重复修改。"
    edits = data["receipt"]["changes"]
    lines = []
    for l in edits:
        label = l["name"] + " · " + l["variant_label"]
        lines.append(
            "已移出 " + label + "。"
            if l["quantity"] == 0
            else label + " 的数量已改为 " + str(l["quantity"]) + " 件。"
        )
    if not edits:
        lines.append("购物车已经是空的，无需再移除。")
    lines.append(
        "本次操作后的购物车还有 "
        + str(sum(l["quantity"] for l in data["cart"]["lines"]))
        + " 件商品。"
    )
    return "\n".join(lines)


async def handle(job, st, s, read_tool):
    text = st["goal"].strip()
    # An old cart context never grants authority over an unrelated service or order request.
    if "购物车" not in text and re.search(
        r"退货|退鼠标|退款|售后|订单|维修|换货|发票|投诉|人工|物流", text
    ):
        return None
    pending = st.get("cart_pending") or {}
    context = bool(pending) or st.get("topic") == "cart"
    request = intent(text, context)
    if context and re.search(
        r"删了吗|移除了吗|加进去了吗|加上了吗|成功了吗|改好了吗|原操作|操作结果|还在吗",
        text,
    ):
        with db() as c:
            row = c.execute(
                "SELECT id FROM cart_command WHERE owner=%s AND shop=%s AND chat=%s ORDER BY created DESC LIMIT 1",
                (s.owner, s.shop, job["chat"]),
            ).fetchone()
        if row:
            result = await read_tool(
                "get_cart_command", {"command_ref": str(row["id"])}
            )
            return {
                "item_handled": True,
                "topic": "cart",
                "reply": receipt_reply(result["data"])
                if result.get("ok")
                else result["error"]["message"],
                "observed": {"get_cart_command": result},
                "tools_used": 1,
                "cart_pending": {},
            }
    if (
        request
        and request["mode"] not in {"cancel", "explain"}
        and len([f for f in FAMILIES if f in text]) > 1
    ):
        return {
            "item_handled": True,
            "topic": "cart",
            "cart_pending": {},
            "reply": "你提到了不止一类商品。请先告诉我要修改哪一件、保留几件，我逐项核对，避免改错。",
        }
    if context and request is None and re.search(r"不想要了|不买了|算了", text):
        return {
            "item_handled": True,
            "topic": "cart",
            "cart_pending": {},
            "reply": "好的，先不买。购物车我先保留着；如果需要移除，告诉我要删哪一件就行。",
        }
    if request is None and pending:
        if text in {"算了", "不改了", "先不动", "先不改", "不用了", "取消", "不要了"}:
            request = {"mode": "cancel"}
        elif (
            any(
                value and value in text
                for option in pending.get("options", [])
                for value in (
                    option["name"],
                    option["sku"],
                    option.get("variant_label"),
                )
            )
            or re.search(r"第[一二三四五六七八九1-9](?:个|件|款|种)", text)
        ) and not re.search(r"想买|推荐|订单|退货|加入", text):
            request = pending
        elif re.fullmatch(r"(?:谢谢|好的|好|嗯|知道了)[。！!\s]*", text):
            return {
                "item_handled": True,
                "topic": "cart",
                "cart_pending": pending,
                "reply": "不客气。刚才还没有确定要修改哪一项，我先保留购物车，等你选好。",
            }
    if request is None:
        return None
    base = {
        "item_handled": True,
        "topic": "cart",
        "cart_pending": {},
        "selection_released": True,
    }
    if request["mode"] == "cancel":
        return {**base, "reply": "好的，这次不修改购物车。"}
    if request["mode"] == "explain":
        return {
            **base,
            "reply": "可以。告诉我购物车里要移除的商品或想保留的数量，我会先核对具体规格；这次只是说明，没有修改。",
        }
    # A restarted worker resumes the immutable original command, never reapplies a relative change.
    with db() as c:
        old = c.execute(
            "SELECT id FROM cart_command WHERE id=%s AND owner=%s AND shop=%s",
            (job["id"], s.owner, s.shop),
        ).fetchone()
    if old:
        result = await read_tool("apply_cart_command", {"command_ref": str(old["id"])})
        return {
            **base,
            "reply": receipt_reply(result["data"])
            if result.get("ok")
            else result["error"]["message"],
            "tools_used": 1,
            "observed": {"apply_cart_command": result},
        }
    result = await read_tool("get_cart", {})
    fresh = {"get_cart": result}
    if not result.get("ok"):
        return {
            **base,
            "reply": result["error"]["message"],
            "observed": fresh,
            "tools_used": 1,
        }
    bag = result["data"]
    if not bag["lines"]:
        return {
            **base,
            "reply": "你的购物车现在是空的，没有需要移除或调整数量的商品。",
            "observed": fresh,
            "tools_used": 1,
        }
    payload = {
        "mode": "set",
        "sku": None,
        "previous": 0,
        "quantity": 0,
        "version": None,
    }
    if request["mode"] == "clear":
        payload.update(mode="clear", version=bag["version"])
    else:
        chosen = targets(text, bag["lines"])
        if re.search(r"第[一二三四五六七八九1-9](?:个|件|款|种)", text):
            shown_version = pending.get("version") or (
                st.get("evidence", {}).get("get_cart", {}).get("data") or {}
            ).get("version")
            if shown_version != bag["version"]:
                chosen = bag["lines"] if len(bag["lines"]) > 1 else []

        if len(chosen) != 1:
            labels = "；".join(
                l["name"] + " · " + l["variant_label"]
                for l in (chosen or bag["lines"])[:6]
            )
            return {
                **base,
                "cart_pending": {
                    **request,
                    "options": chosen or bag["lines"],
                    "version": bag["version"],
                },
                "reply": (
                    "购物车里有几种可能的规格，请告诉我要改哪一项："
                    if chosen
                    else "没有匹配到你说的商品。购物车里有："
                )
                + labels
                + "。这次还没有修改。",
                "observed": fresh,
                "tools_used": 1,
            }
        l = chosen[0]
        quantity = (
            0
            if request["mode"] == "remove"
            else request["quantity"]
            + (l["quantity"] if request["mode"] == "delta" else 0)
        )
        if not 0 <= quantity <= 99:
            return {
                **base,
                "reply": "修改后的数量需要在 0—99 件之间。告诉我要保留几件，填 0 表示移除。",
                "cart_pending": request,
                "observed": fresh,
                "tools_used": 1,
            }
        if quantity == l["quantity"]:
            return {
                **base,
                "reply": l["name"]
                + " · "
                + l["variant_label"]
                + " 现在就是 "
                + str(quantity)
                + " 件，不需要重复修改。",
                "observed": fresh,
                "tools_used": 1,
            }
        payload.update(sku=l["sku"], previous=l["quantity"], quantity=quantity)
    try:
        operation = cart_commands.prepare(s, job["id"], payload, chat=job["chat"])
    except BusinessError as exc:
        return {**base, "reply": str(exc), "observed": fresh, "tools_used": 1}
    result = await read_tool("apply_cart_command", {"command_ref": str(operation)})
    fresh["apply_cart_command"] = result
    return {
        **base,
        "reply": receipt_reply(result["data"])
        if result.get("ok")
        else result["error"]["message"],
        "observed": fresh,
        "evidence": {**st.get("evidence", {}), **fresh},
        "tools_used": 2,
    }
