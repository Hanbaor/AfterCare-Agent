"""Deterministic service actions with typed selections and verified MCP evidence."""

import re
from .db import db, emit
from .conversation import declines_service, requests_handoff
from .cart_dialogue import handle as handle_cart
from .tracking_dialogue import handle as handle_tracking, wants_tracking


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


def references(text, items):
    explicit = list(
        dict.fromkeys(int(v) for v in re.findall(r"商品\s*(\d{1,12})", text))
    )
    if explicit:
        return explicit
    if re.search(r"前[两2]款|前[两2]个", text):
        return [p["id"] for p in items[:2]]
    numbers = []
    for raw in re.findall(r"第([一二三四五六123456])(?:个|款|件)?", text):
        idx = int(raw) - 1 if raw.isdecimal() else "一二三四五六".index(raw)
        if idx >= len(items):
            return []
        if items[idx]["id"] not in numbers:
            numbers.append(items[idx]["id"])
    if numbers:
        return numbers
    if len(items) == 1 and re.search(r"这|它|加入|放入", text):
        return [items[0]["id"]]
    if len(items) == 2 and re.search(r"这[两2]款|这[两2]个", text):
        return [p["id"] for p in items]
    return []


def reply_for(name, result):
    if not result.get("ok"):
        return (result.get("error") or {}).get(
            "message", "暂时没有取得结果，请稍后重试。"
        )
    d = result["data"]
    if name == "get_shop_capabilities":
        labels = "、".join(v["label"] for v in d.get("services", []))
        return (
            "我可以协助："
            + labels
            + "。\n\n当前未接入："
            + "、".join(d.get("unavailable", []))
            + "。"
            + d.get("note", "")
        )
    if name == "compare_products":
        items = d["items"]
        lines = [
            "已经重新读取这 " + str(len(items)) + " 件商品，具体差异见下方对比卡。"
        ]
        for p in items:
            price = (
                f"¥{p['price_cents'] / 100:.2f} 起"
                if p["price_cents"] is not None
                else "当前没有可售规格"
            )
            lines.append(p["name"] + "：" + price + "。")
        lines.append(
            "这里只能比较商城已有的价格、库存和规格；未提供的游戏性能、兼容性等参数仍需核实。"
        )
        return "\n\n".join(lines)
    if name == "prepare_cart_addition":
        return (
            "已为 "
            + d["product"]["name"]
            + " 打开了购物车核对卡。请在卡片中选择规格和数量，核对后确认加入；操作进度以卡片中的商城回执为准。"
        )
    if name == "get_cart":
        if not d["lines"]:
            return (
                "你的购物车目前是空的。可以先说说想买什么商品和预算，我帮你查在售款式。"
            )
        return f"购物车当前有 {len(d['lines'])} 种规格、共 {d['quantity']} 件，商品合计 ¥{d['total_cents'] / 100:.2f}。可以在下方查看明细，库存与结算价格仍会重新核对。"
    if name == "get_order_service_status":
        return f"订单 {d['order_sn']} 当前状态：{d['status']}。履约方式：{d['fulfillment']}。\n\n{d['tracking_note']}\n{d['next_step']}"
    if name == "append_service_message":
        return (
            "补充内容已保存到原服务单，客服可以继续查看处理。服务编号："
            + str(d["ticket_ref"])
            + "。"
        )
    if name in ("create_service_request", "create_handoff"):
        return (
            "已登记你的服务诉求，服务编号："
            + str(d["ticket_ref"])
            + "，等待客服受理。可以继续在这里补充说明，或打开服务记录上传图片；登记不表示已完成履约。"
        )
    return "已核对最新信息。"


async def handoff(job, st, s, selected, read_tool):
    text = st["goal"].strip()
    if re.search(r"(?:怎么|如何|在哪里|在哪).{0,6}(?:转人工|联系人工|找客服)", text):
        return {
            "item_handled": True,
            "reply": "可以点输入框旁的“转人工”，也可以直接告诉我需要人工处理的问题。我会把已核对的信息一起保留到服务单。",
        }
    fresh = {}
    mentioned = re.search(r"\b((?:SW|AC|EV|QA|BUY-)[A-Za-z0-9-]{4,64})\b", text)
    order_args = (
        {"order_ref": mentioned.group(1)}
        if mentioned
        else {"order_item_ref": selected}
        if selected and not st.get("selection_released")
        else None
    )
    if order_args:
        value = await read_tool("get_order_service_status", order_args)
        fresh["get_order_service_status"] = value
        if value.get("ok") and re.search(r"退|售后", text):
            fresh["list_after_sales"] = await read_tool(
                "list_after_sales", {"order_ref": value["data"]["order_ref"]}
            )
    elif "购物车" in text:
        fresh["get_cart"] = await read_tool("get_cart", {})
    elif wants_tracking(text):
        fresh["list_after_sales"] = await read_tool("list_after_sales", {})
    value = await read_tool(
        "create_handoff", {"case_ref": str(job["chat"]), "issue": text[:300]}
    )
    fresh["create_handoff"] = value
    reply = reply_for("create_handoff", value)
    if value.get("ok"):
        saved = await read_tool(
            "append_service_message",
            {
                "ticket_ref": value["data"]["ticket_ref"],
                "message": text,
                "message_key": str(job["id"]),
            },
        )
        fresh["append_service_message"] = saved
        if not saved.get("ok"):
            reply += "完整补充说明暂未确认保存，可以在原服务单继续补充。"

    with db() as c:
        emit(c, s, "conversation_mode", {"topic": "service"}, job["chat"])
    return {
        "item_handled": True,
        "topic": "service",
        "cart_pending": {},
        "reply": reply,
        "observed": fresh,
        "evidence": {**st.get("evidence", {}), **fresh},
        "tools_used": len(fresh),
        "messages": [*st["messages"], {"role": "assistant", "content": reply}],
    }


async def handle(job, st, s, selected, read_tool):
    text = st["goal"].strip()
    hint = job.get("customer_intent")
    if not hint and requests_handoff(text):
        return await handoff(job, st, s, selected, read_tool)
    tracked = await handle_tracking(job, st, s, selected, read_tool)
    if tracked is not None:
        return tracked
    if not hint:
        cart_result = await handle_cart(job, st, s, read_tool)
        if cart_result is not None:
            return cart_result
    items = candidates(st)
    ids = references(text, items)
    name, args, topic = None, {}, None
    specific_reply = None
    if not hint and re.search(
        r"(?:取消|关闭).{0,6}订单|订单.{0,8}(?:取消|关闭)|(?:修改|更改|改一下).{0,8}(?:收货地址|配送地址)",
        text,
    ):
        if re.search(r"(?:不想|不要|不用|别|不).{0,4}(?:取消|关闭|修改|更改)", text):
            return {
                "item_handled": True,
                "reply": "好的，这次不取消或修改订单。可以继续告诉我需要查询什么。",
            }
        name, args, topic = "get_shop_capabilities", {}, "after_sales"
        specific_reply = "当前客服还不能直接取消商城订单或修改收货地址。可以先帮你查询订单状态；需要商家处理时，可在「人工服务」登记诉求。这次没有取消或修改订单。"
    elif (
        not hint and re.search(r"预约|排期", text) and re.search(r"改|取消|重新", text)
    ):
        name, args, topic = "get_shop_capabilities", {}, "service"
        specific_reply = "当前还不能直接修改或取消维修预约。我可以查询本人的服务记录，或把你希望调整的时间交给人工核对；登记诉求不代表排期已修改。你可以先打开「人工服务」找到原服务单。"
    elif not hint and re.search(
        r"你.*能做什么|有哪些服务|客服.*功能|优惠券|怎么支付|支持.*支付|提供哪些服务",
        text,
    ):
        name, args, topic = "get_shop_capabilities", {}, "general"
    elif hint:
        ids = hint["product_ids"]
        name = {
            "compare": "compare_products",
            "cart_preview": "prepare_cart_addition",
            "product_detail": "get_product",
        }[hint["kind"]]
        args = (
            {"product_ids": ids}
            if name == "compare_products"
            else {"product_id": ids[0]}
        )
        if name == "prepare_cart_addition":
            args["quantity"] = hint.get("quantity", 1)
        topic = "shopping"
    elif (
        re.search(r"对比|比较|区别|差异", text)
        and (items or ids)
        and not re.search(r"订单.*(?:对比|比较|区别)", text)
    ):
        if len(ids) < 2:
            return {
                "reply": "请在商品卡上勾选 2—3 件要对比的商品，再点“对比所选”，这样不会选错款式。",
                "item_handled": True,
            }
        name, args, topic = "compare_products", {"product_ids": ids}, "shopping"
    elif re.search(r"(?:加|放入|加入).{0,8}购物车", text):
        if re.search(r"不要|不用|不想|取消", text):
            return {
                "reply": "好的，暂时不加入购物车。你可以继续比较或查看商品。",
                "item_handled": True,
            }
        if len(ids) != 1:
            return {
                "reply": "请先在商品卡上点“加入购物车”，选择要加入的具体商品和规格。",
                "item_handled": True,
            }
        quantity = re.search(r"(\d{1,2})\s*(?:件|个)", text)
        name, args, topic = (
            "prepare_cart_addition",
            {
                "product_id": ids[0],
                "quantity": int(quantity.group(1)) if quantity else 1,
            },
            "shopping",
        )
    elif "购物车" in text:
        name, args, topic = "get_cart", {}, "cart"
    elif re.search(r"物流|发货|配送|自提|订单状态|订单.*到哪", text) and not re.search(
        r"催单|催发货|催配送|投诉", text
    ):
        order = re.search(r"订单\s*([A-Za-z0-9-]{5,64})", text)
        if order:
            name, args = "get_order_service_status", {"order_ref": order.group(1)}
        elif selected:
            name, args = "get_order_service_status", {"order_item_ref": selected}
        else:
            # Show only owned candidates; do not guess which recent order is meant.
            result = await read_tool("search_orders", {})
            with db() as c:
                emit(c, s, "service_entry", {"kind": "order_status"}, job["chat"])
            return {
                "reply": "请先点“选择订单”，选中需要查询的商品。我会核对该订单的状态；没有快递接口时不会编造轨迹。",
                "observed": {"search_orders": result},
                "evidence": {**st.get("evidence", {}), "search_orders": result},
                "item_handled": True,
                "tools_used": 1,
            }
        topic = "after_sales"
    if name is None:
        supplement = re.fullmatch(
            r"(?:给(?:刚才|原来|这个|该)?(?:的)?(?:服务单|工单))?补充(?:工单|说明|内容|材料)?[：:]\s*(.+)",
            text,
            re.S,
        )
        if supplement:
            facts = st.get("evidence", {})
            ticket = next(
                (
                    facts[k].get("data", {}).get("ticket_ref")
                    for k in (
                        "append_service_message",
                        "get_service_request",
                        "create_service_request",
                        "create_handoff",
                    )
                    if facts.get(k, {}).get("ok")
                    and facts[k].get("data", {}).get("ticket_ref")
                ),
                None,
            )
            if not ticket:
                return {
                    "reply": "还没有确定要补充的服务单。请先打开原服务记录，或告诉我服务编号。",
                    "item_handled": True,
                }
            name, args = (
                "append_service_message",
                {
                    "ticket_ref": ticket,
                    "message": supplement.group(1),
                    "message_key": str(job["id"]),
                },
            )
            topic = "service"
        elif (
            not declines_service(text)
            and re.search(r"帮我|我要|请.*登记|申请", text)
            and not re.search(r"怎么|如何|能不能|可不可以|条件|是否|[吗?？]", text)
        ):
            types = [
                ("投诉", "COMPLAINT"),
                ("发票|开票", "INVOICE"),
                ("维修|报修", "REPAIR"),
                ("换货", "EXCHANGE"),
                ("催单|催发货|催配送", "DELIVERY"),
            ]
            category = next(
                (kind for pattern, kind in types if re.search(pattern, text)), None
            )
            if category:
                name, args, topic = (
                    "create_service_request",
                    {
                        "category": category,
                        "description": text,
                        "order_item_ref": selected,
                    },
                    "service",
                )
    if name is None:
        return None
    if name == "prepare_cart_addition":
        topic = "cart"
    result = await read_tool(name, args)
    fresh = {name: result}
    reply = (
        reply_for(name, result)
        if name != "get_product" or not result.get("ok")
        else "已查询该商品，规格与库存见商品卡；尚未提供的性能参数不能推断。"
    )
    if specific_reply and result.get("ok"):
        reply = specific_reply
    active = st.get("active_products")
    if name in ("compare_products", "get_product", "prepare_cart_addition"):
        d = result.get("data") or {}
        active = (
            d.get("items", [])
            if name == "compare_products"
            else [d.get("product")]
            if name == "prepare_cart_addition" and result.get("ok")
            else [d]
            if result.get("ok")
            else []
        )
    with db() as c:
        emit(
            c,
            s,
            "conversation_mode",
            {"topic": topic or "service", "reason": name},
            job["chat"],
        )
    return {
        "topic": topic or st.get("topic"),
        "selection_released": True
        if topic == "shopping"
        else st.get("selection_released", False),
        "observed": fresh,
        "active_products": active,
        "evidence": {**st.get("evidence", {}), **fresh},
        "reply": reply,
        "item_handled": True,
        "cart_pending": {},
        "tools_used": len(fresh),
        "messages": [*st["messages"], {"role": "assistant", "content": reply}],
    }
