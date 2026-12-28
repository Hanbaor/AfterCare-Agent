"""Customer-facing record selection backed by owned MCP queries, never internal IDs."""

import re
from .db import db, emit
from .conversation import requests_handoff

PHASE = {
    "WAITING_APPROVAL": "待本人确认",
    "APPROVED": "已确认，等待登记",
    "SUBMITTING": "正在登记",
    "UNKNOWN": "正在核对结果",
    "NEEDS_REVIEW": "人工核查中",
    "SUCCEEDED": "申请已登记",
    "REJECTED": "需要重新核对",
    "EXPIRED": "方案已过期",
    "CANCELLED": "草稿已撤销",
    "SUPERSEDED": "已更新方案",
}


def wants_tracking(text):
    if re.search(r"条件|政策|资格|规则|期限", text) and not re.search(
        r"进度|到账|记录|状态", text
    ):
        return False
    return bool(
        re.search(
            r"售后记录|退款记录|申请记录|退货记录|(?:售后|退货|退款|申请).{0,15}(?:进度|状态|到哪|到账|到帐|怎么样|审核|处理完|查一下|查查)|(?:查|查询|看看).{0,8}(?:售后|退款|退货|申请)|退款.*退了[吗没]|商家.*处理完成",
            text,
        )
    )


def choices(data):
    result = []
    for r in data.get("applications", []):
        result.append(
            {
                "kind": "application_status",
                "record_ref": str(r["application_ref"]),
                "order_item_ref": r.get("order_item_ref"),
                "title": r.get("title") or "售后申请",
                "status": r["status"],
                "amount_cents": r.get("amount_cents"),
                "sku": r.get("variant_label") or r.get("sku"),
                "quantity": r.get("quantity"),
                "created": r.get("created_at"),
                "url": "/returns?application=" + str(r["application_ref"]),
            }
        )
    for r in data.get("pending", []):
        p = r["proposal"]
        result.append(
            {
                "kind": "action_status",
                "record_ref": str(r["action_ref"]),
                "order_item_ref": p.get("order_item_ref"),
                "title": p["title"],
                "status": PHASE.get(r["state"], "需要核对"),
                "amount_cents": p.get("amount_cents"),
                "sku": p.get("variant_label") or p.get("sku"),
                "quantity": p.get("quantity"),
                "created": r.get("created"),
                "url": "/confirm/" + str(r["action_ref"]),
            }
        )
    return sorted(result, key=lambda row: row["kind"] != "action_status")


def describe(kind, data):
    if kind == "action_status":
        state = data["state"]
        title = data["proposal"]["title"]
        variant = data["proposal"].get("variant_label") or data["proposal"].get("sku")
        if variant:
            title += f"（{variant}）"
        message = title + " 的申请方案：" + PHASE.get(state, "需要核对") + "。"
        if state == "WAITING_APPROVAL":
            message += "请先在确认页核对并确认，之后才会登记申请。"
        elif state in {"UNKNOWN", "SUBMITTING"}:
            message += (
                "原操作的结果仍待核对，暂时不能判断是否登记成功，请不要重复申请。"
            )
        elif state == "NEEDS_REVIEW":
            message += "原操作仍需人工核对，不能当成已经退款。"
        elif state == "REJECTED":
            message += (data.get("last_error") or {}).get(
                "message", "请回到订单重新核对。"
            )
        return message
    status = data["status"]
    title = data.get("title") or "这条售后"
    variant = data.get("variant_label") or data.get("sku")
    if variant:
        title += f"（{variant}）"
    text = title + " 的售后目前为「" + status + "」。"
    if status == "处理完成":
        text += "这是商家的售后处理状态，不能据此确认钱已到账。到账情况请以你的支付账户记录为准。"
    elif status == "待商家审核":
        text += "申请已经登记，正在等待商家审核，还不是退款获批或到账。"
    elif status == "退货中":
        text += "商家正在处理退货；目前没有可核实的资金到账结果。"
    elif status == "商家已拒绝":
        text += "可以打开详情核对记录；如果需要核实原因，告诉我“请人工核实这笔售后”。"
    else:
        text += "这个状态需要进一步核实，目前不能判断退款结果。"
    return text


async def handle(job, st, s, selected, read_tool):
    text = st["goal"].strip()
    hint = job.get("customer_intent") or {}
    item_requested = hint.get("kind") == "item_after_sales"
    known = st.get("tracking_choices") or []
    selection = (
        hint if hint.get("kind") in {"application_status", "action_status"} else None
    )
    if hint and not item_requested and selection is None:
        return None
    if item_requested and not selected:
        return {"item_handled": True, "reply": "请从订单详情选择要查询的商品。"}
    if not selection and requests_handoff(text):
        return None
    if not selection and (
        re.search(
            r"(?:不用|不想|先不|别|不要).{0,4}(?:查|看).{0,8}(?:退款|退货|售后|申请|进度)",
            text,
        )
        or st.get("topic") == "tracking"
        and re.fullmatch(r"(?:我)?(?:先)?(?:不查了|不看了|算了)[。!！]*", text)
    ):
        return {
            "item_handled": True,
            "topic": "general",
            "tracking_choices": [],
            "tracking_selected": None,
            "reply": "好的，先不继续查询这笔售后。你还想了解什么？",
        }

    if st.get("topic") == "tracking" and not selection:
        ordinal = re.fullmatch(
            r"(?:那|嗯|看|查|就|选)?(?:一下)?第([一二三四五六七八九1-9])(?:个|条|笔|件)(?:的)?(?:进度|状态)?(?:呢|吧)?[。！!?？\s]*",
            text,
        )
        if ordinal:
            raw = ordinal.group(1)
            index = int(raw) - 1 if raw.isdecimal() else "一二三四五六七八九".index(raw)
            if index < len(known):
                selection = known[index]
            else:
                return {
                    "item_handled": True,
                    "reply": "列表里没有这一项，请点对应记录的“查询进度”。",
                }
        elif re.fullmatch(
            r"(?:这[个条笔]|刚才那[个条笔]|它).{0,10}(?:进度|状态|退了吗|到哪了|怎么样|到账了吗|到账了没)[？?。]*",
            text,
        ):
            selection = st.get("tracking_selected")
    if not selection and not item_requested and not wants_tracking(text):
        return None
    order = re.search(r"\b((?:SW|AC|EV|QA)[A-Za-z0-9-]{5,64})\b", text)
    scoped_item = selected if (
        item_requested
        or not selection and not order and not st.get("selection_released")
        and not re.search(r"全部|所有|其他", text)
    ) else None
    selected_record = next(
        (record for record in known if selection and record["kind"] == selection["kind"]
         and record["record_ref"] == selection["record_ref"]),
        None,
    )
    attached_item = scoped_item or (
        selected if selected and (selected_record or {}).get("order_item_ref") == selected else None
    )
    with db() as c:
        emit(c, s, "conversation_mode", {"topic": "tracking", "order_item_ref": attached_item}, job["chat"])
    fresh = {}
    reads = 0

    async def use(name, args):
        nonlocal reads
        reads += 1
        r = await read_tool(name, args)
        fresh[name] = r
        return r

    if not selection:
        if scoped_item:
            result = await use("list_after_sales", {"order_item_ref": scoped_item})
            if not result.get("ok"):
                error = result.get("error") or {}
                return {
                    "item_handled": True,
                    "reply": error.get("message", "暂时无法读取这件商品的售后进度。")
                    + ("。可以从买家售后页面查询。" if error.get("code") == "MERCHANT_PERMISSION_DENIED" else ""),
                    "observed": fresh,
                    "tools_used": reads,
                }
            known = choices(result["data"])
            partial = result["data"].get("partial", False)
            more = False
        else:
            params = {"order_ref": order.group(1)} if order else {}
            pages = [
                await use("search_after_sales_records", {**params, "kind": kind, "status": status, "limit": size})
                for kind, status, size in (
                    ("applications", "all", 10),
                    ("tasks", "todo", 5),
                    ("tasks", "progress", 5),
                )
            ]
            partial = any(not page.get("ok") for page in pages)
            applications = (
                (pages[0].get("data") or {}).get("items", []) if pages[0].get("ok") else []
            )
            pending = [
                row for page in pages[1:] if page.get("ok") for row in page["data"]["items"]
            ]
            more = any((page.get("data") or {}).get("next_cursor") for page in pages)
            known = choices({"applications": applications, "pending": pending})
        if len(known) == 1 and not more and not partial:
            selection = known[0]
        else:
            with db() as c:
                emit(
                    c,
                    s,
                    "after_sales_choices",
                    {
                        "items": known[:10],
                        "shown": min(10, len(known)),
                        "has_more": bool(more or len(known) > 10),
                        "partial": partial,
                    },
                    job["chat"],
                )
            reply = (
                "查到了几条本人的售后记录。点对应记录的“查询进度”可以继续核对。"
                if known
                else "这件商品暂无可核对的售后申请或待确认方案。"
                if scoped_item
                else "这次没有查到本人已有的售后申请或待确认方案。可以在「我的订单」选择具体商品后再次查询。"
            )
            if partial:
                reply = (
                    "已读取到下面这些记录，但另有部分信息暂时无法取得，不能据此判断全部申请状态。可以先选一条核对，或稍后刷新。"
                    if known
                    else "这次没有完整读取售后记录，不能据此判断有没有申请。请稍后重试，或联系人工核对。"
                )
            return {
                "item_handled": True,
                "topic": "tracking",
                "cart_pending": {},
                "tracking_choices": known[:10],
                "tracking_selected": None,
                "reply": reply,
                "observed": fresh,
                "evidence": {**st.get("evidence", {}), **fresh},
                "tools_used": reads,
            }
    kind = selection["kind"]
    ref = selection["record_ref"]
    name = "get_action" if kind == "action_status" else "get_after_sales_application"
    result = await use(
        name, {"action_ref" if kind == "action_status" else "application_ref": ref}
    )
    if result.get("ok"):
        d = result["data"]
        reply = describe(kind, d)
        if (
            kind == "action_status"
            and d["state"] == "SUCCEEDED"
            and d.get("application")
        ):
            result = await use(
                "get_after_sales_application",
                {"application_ref": str(d["application"])},
            )
            if result.get("ok"):
                kind = "application_status"
                ref = str(d["application"])
                d = result["data"]
                reply = describe(kind, d)
            else:
                reply = "原申请已经登记，但这次没有读到商城最新处理状态。可以稍后再查，或请人工核实。"
        if result.get("ok"):
            with db() as c:
                emit(
                    c,
                    s,
                    "after_sales_status",
                    {
                        "kind": kind,
                        "record_ref": ref,
                        "title": d["proposal"]["title"]
                        if kind == "action_status"
                        else d.get("title"),
                        "status": PHASE.get(d["state"], "需要核对")
                        if kind == "action_status"
                        else d["status"],
                        "message": reply,
                        "url": "/confirm/" + ref
                        if kind == "action_status"
                        else "/returns?application=" + ref,
                    },
                    job["chat"],
                )
    else:
        reply = result["error"]["message"] + "。请从本人的售后记录重新选择。"
    return {
        "item_handled": True,
        "topic": "tracking",
        "cart_pending": {},
        "tracking_choices": known,
        "tracking_selected": {"kind": kind, "record_ref": ref}
        if result.get("ok")
        else None,
        "reply": reply,
        "observed": fresh,
        "evidence": {**st.get("evidence", {}), **fresh},
        "tools_used": reads,
    }
