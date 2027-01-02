"""Deterministic service actions with typed selections and verified MCP evidence."""

import re
from .db import db, emit
from .conversation import declines_service, requests_handoff
from .cart_dialogue import handle as handle_cart
from .tracking_dialogue import handle as handle_tracking, wants_tracking
from . import service_dialogue


from .product_context import (
    candidates,
    references,
    color_hint,
    addition_request,
    requested_quantity,
)
from .product_dialogue import handle as handle_product, answer as product_answer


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
            "这里只能比较商城已有的价格、库存和规格；未提供的音色听感、实弹手感或设备兼容性等参数仍需核实。"
        )
        return "\n\n".join(lines)
    if name == "prepare_cart_addition":
        chosen = next(
            (v for v in d["product"]["variants"] if v["sku"] == d.get("suggested_sku")),
            None,
        )
        if chosen:
            return f"已带入 {d['product']['name']} 的{chosen['label']}，数量 {d['quantity']} 件。请在卡片核对后确认加入，处理结果会更新在这张卡片上。"
        return f"已为 {d['product']['name']} 打开购物车核对卡，请选择规格和数量后确认加入；处理结果会更新在这张卡片上。"
    if name == "get_cart":
        if not d["lines"]:
            return (
                "你的购物车目前是空的。可以先说说想买什么商品和预算，我帮你查在售款式。"
            )
        return f"购物车当前有 {len(d['lines'])} 种规格、共 {d['quantity']} 件，商品合计 ¥{d['total_cents'] / 100:.2f}。可以在下方查看明细，库存与结算价格仍会重新核对。"
    if name == "get_order_service_status":
        lines = [f"订单 {d['order_sn']} 当前状态：{d['status']}。履约方式：{d['fulfillment']}。"]
        if d.get("tracking_no"):
            lines.append(f"快递运单号：{d['tracking_no']}")
        events = d.get("tracking_events") or []
        if events:
            lines.append("最新物流轨迹：")
            for ev in events[:3]:
                loc = f" · {ev['location']}" if ev.get("location") else ""
                lines.append(f"- [{ev.get('stage_label') or ev.get('stage')}{loc}] {ev.get('description', '')}")
        else:
            lines.append(d["tracking_note"])
        lines.append(d["next_step"])
        return "\n".join(lines)
    if name == "search_service_requests":
        if not d["items"]:
            return "本次条件下没有查到本人的服务记录。你可以调整条件，或打开完整服务记录继续查找。"
        return f"找到 {d['total']} 条符合条件的本人服务记录，先展示其中 {min(10, len(d['items']))} 条。可以点“查看回复”，也可以说第几条，我会重新读取那条记录的最新情况。"
    if name == "get_service_request":
        labels = {
            "OPEN": "等待受理",
            "IN_PROGRESS": "客服处理中",
            "IN_REVIEW": "退货核查中",
            "RESOLVED": "处理已结束",
        }
        latest = d.get("latest_operator_message")
        if not latest:
            latest = next(
                (m for m in reversed(d.get("messages", [])) if m["role"] == "operator"),
                None,
            )
        subject = d.get("subject") or "服务记录"
        return (
            "工单号 "
            + str(d.get("ticket_ref") or d.get("id"))
            + "：关于“"
            + subject
            + "”，目前是「"
            + labels.get(d["status"], "状态待核实")
            + "」。"
            + (
                "\n\n客服最近回复：" + latest["body"]
                if latest
                else "目前没有查到客服的公开回复，可以在记录里继续补充问题。"
            )
        )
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
    if (job.get("customer_intent") or {}).get(
        "kind"
    ) != "handoff_request" and re.search(
        r"(?:怎么|如何|在哪里|在哪).{0,6}(?:转人工|联系人工|找客服)"
        r"|(?:人工|客服).{0,8}(?:怎么|如何|在哪里|在哪).{0,3}(?:联系|转|找)",
        text,
    ):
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
            return_scope = {"order_ref": value["data"]["order_ref"]} if mentioned else order_args
            fresh["list_after_sales"] = await read_tool(
                "list_after_sales", return_scope
            )
    elif "购物车" in text and not re.search(r"运费|包邮|怎么|为什么|政策|规则|合并|能.*吗", text):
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
        "selection_released": True,
        "service_selected": service_dialogue.selected(value["data"])
        if value.get("ok")
        else None,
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
    service_hint = hint or service_dialogue.reference(text, st)
    if service_hint and service_hint.get("message"):
        return {"item_handled": True, "reply": service_hint["message"]}
    if service_hint and service_hint.get("kind") == "service_list":
        result = await read_tool(
            "search_service_requests",
            {"category": service_hint["category"], "limit": 10},
        )
        fresh = {"search_service_requests": result}
        with db() as c:
            emit(c, s, "conversation_mode", {"topic": "service"}, job["chat"])
        return {
            "item_handled": True,
            "topic": "service",
            "selection_released": True,
            "service_choices": result["data"]["items"][:10] if result.get("ok") else [],
            "service_selected": None,
            "cart_pending": {},
            "observed": fresh,
            "evidence": {**st.get("evidence", {}), **fresh},
            "tools_used": 1,
            "reply": reply_for("search_service_requests", result),
        }
    if service_hint and service_hint.get("kind") == "service_status":
        result = await read_tool(
            "get_service_request", {"ticket_ref": service_hint["record_ref"]}
        )
        fresh = {"get_service_request": result}
        with db() as c:
            emit(c, s, "conversation_mode", {"topic": "service"}, job["chat"])
        return {
            "item_handled": True,
            "topic": "service",
            "selection_released": True,
            "cart_pending": {},
            "observed": fresh,
            "evidence": {**st.get("evidence", {}), **fresh},
            "tools_used": 1,
            "reply": reply_for("get_service_request", result),
            "service_selected": service_dialogue.selected(result["data"])
            if result.get("ok")
            else None,
        }
    if hint and hint.get("kind") == "handoff_request":
        return await handoff(job, st, s, selected, read_tool)
    if not hint and requests_handoff(text):
        return await handoff(job, st, s, selected, read_tool)
    tracked = await handle_tracking(job, st, s, selected, read_tool)
    if tracked is not None:
        return tracked
    if not hint:
        cart_result = await handle_cart(job, st, s, read_tool)
        if cart_result is not None:
            return cart_result
    if not hint and re.search(r"配一套|组一套|搭一套|配单|整套装备|全套设备|套装方案|设备搭配|rig", text, re.I):
        m_budget = re.search(r"(\d{3,6})\s*(?:元|块|rmb|以内|左右|预算)?", text, re.I)
        m_wan = re.search(r"(\d(?:\.\d)?)\s*万", text)
        if m_wan:
            budget = int(float(m_wan.group(1)) * 10000)
        elif m_budget:
            budget = int(m_budget.group(1))
        else:
            budget = 8000
        result = await read_tool("build_instrument_rig", {"budget_yuan": max(800, min(200000, budget)), "scenario": text[:100]})
        fresh = {"build_instrument_rig": result}
        d = result.get("data") or {}
        if result.get("ok") and d.get("slots"):
            lines = [f"已按预算 ¥{d['budget_cents'] // 100:,} 为你配好【{d['title']}】（当前合计 ¥{d['total_cents'] / 100:,.2f}）："]
            for sl in d["slots"]:
                top = sl["options"][0]
                lines.append(f"- {sl['role']}：{top['name']}（¥{top['price_cents'] / 100:,.2f}）")
            lines.append("你可以在下方交互配单卡中自由替换任意单品，或一键整套加入购物袋。")
            reply = "\n".join(lines)
        else:
            reply = "暂时未能生成现货配单方案，请尝试调整预算或直接搜索单品。"
        with db() as c:
            emit(c, s, "conversation_mode", {"topic": "shopping"}, job["chat"])
        return {
            "item_handled": True,
            "topic": "shopping",
            "selection_released": True,
            "cart_pending": {},
            "observed": fresh,
            "evidence": {**st.get("evidence", {}), **fresh},
            "tools_used": 1,
            "reply": reply,
        }
    product_result = await handle_product(job, st, s, read_tool)
    if product_result is not None:
        return product_result
    items = candidates(st)
    ids = references(text, items, st.get("focused_product"))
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
        and not re.search(
            r"订单|政策|条款|商家|店铺|运费|配送|顺丰|木架|自提|快递|退货|售后|方式|路线|地铁|驾车",
            text,
        )
    ):
        if len(ids) < 2:
            return {
                "reply": "请在商品卡上勾选 2—3 件要对比的商品，再点“对比所选”，这样不会选错款式。",
                "item_handled": True,
            }
        name, args, topic = "compare_products", {"product_ids": ids}, "shopping"
    elif addition_request(text) or re.search(r"(?:加|放入|加入).{0,8}购物车", text):
        if re.search(r"不要|不用|不想|取消", text):
            return {
                "reply": "好的，暂时不加入购物车。你可以继续比较或查看商品。",
                "item_handled": True,
            }
        if (
            not ids
            and st.get("focused_product")
            and not re.search(r"第[一二三四五六七八九十1-9]|这些|全部", text)
        ):
            ids = [st["focused_product"]["id"]]
        if len(ids) != 1:
            return {
                "reply": "你想加入哪一款？可以说商品卡上的序号，或点对应的“加入购物车”，然后核对规格。",
                "item_handled": True,
            }
        name, args, topic = (
            "prepare_cart_addition",
            {
                "product_id": ids[0],
                "quantity": requested_quantity(text),
                "variant_hint": color_hint(text)
                or (st.get("product_question") or {}).get("variant")
                or None,
            },
            "shopping",
        )
    elif "购物车" in text and not re.search(r"运费|包邮|怎么|为什么|政策|规则|合并|能.*吗", text):
        name, args, topic = "get_cart", {}, "cart"
    elif re.search(r"物流|发货|配送|自提|订单状态|订单.*到哪", text) and not re.search(
        r"催单|催发货|催配送|投诉|运费|包邮|怎么发|多久发|几天到|调校|调琴|支持.{0,4}(?:自提|配送)|可以(?:自提|配送)|政策|规则|区别|路线|导航|高德|怎么走|地铁|公交|驾车|开车|步行|门店|地址|在哪|营业时间|距离|天气|湿度|(?:退货|退款|售后|申请).{0,12}(?:期限|时效|时间内|资格|窗口)",
        text,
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
                "reply": "请先点「选择订单」，选中需要核对的商品，我来帮你查看最新发货、自提备货或物流状态。",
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
            # The selected record is explicit state; an older append result must
            # not redirect a new message after the customer switched records.
            ticket = (
                (st.get("service_selected") or {}).get("ticket_ref")
                if st.get("topic") == "service"
                else None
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
        else product_answer(result["data"], {"kind": "summary"})
    )
    if specific_reply and result.get("ok"):
        reply = specific_reply
    active = st.get("active_products")
    focus = st.get("focused_product")
    if name in ("compare_products", "get_product", "prepare_cart_addition"):
        d = result.get("data") or {}
        if name == "compare_products" and result.get("ok"):
            active = d["items"]
            focus = None
        elif result.get("ok"):
            p = d["product"] if name == "prepare_cart_addition" else d
            focus = {"id": p["id"], "name": p["name"]}
            if not active:
                active = [p]
        else:
            focus = None
    with db() as c:
        emit(
            c,
            s,
            "conversation_mode",
            {
                "topic": topic or "service",
                "reason": name,
                "product": focus if topic in {"shopping", "cart"} else None,
            },
            job["chat"],
        )
    return {
        "topic": topic or st.get("topic"),
        "selection_released": True
        if topic in {"shopping", "service"}
        else st.get("selection_released", False),
        "service_selected": service_dialogue.selected(result["data"])
        if name
        in {"create_service_request", "append_service_message", "get_service_request"}
        and result.get("ok")
        else st.get("service_selected"),
        "service_choices": []
        if name == "create_service_request" and result.get("ok")
        else st.get("service_choices", []),
        "observed": fresh,
        "active_products": active,
        "focused_product": focus,
        "product_question": {}
        if hint and hint.get("kind") in {"product_detail", "cart_preview"}
        else st.get("product_question", {}),
        "evidence": {**st.get("evidence", {}), **fresh},
        "reply": reply,
        "item_handled": True,
        "cart_pending": {},
        "tools_used": len(fresh),
        "messages": [*st["messages"], {"role": "assistant", "content": reply}],
    }
