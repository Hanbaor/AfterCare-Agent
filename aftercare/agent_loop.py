"""Model decision loop, tool execution guards, and conditional routing for the LangGraph agent."""

import json
import re
import time

from langgraph.graph import END

from . import camel_security, model_context, service_dialogue
from .agent_grounding import grounded_reply
from .agent_llm import system_context
from .assistant_tasks import reply_for as assistance_reply
from .conversation import (
    cancels_return,
    cannot_help,
    claims_handoff,
    conditional_handoff,
    declines_service,
    lookup_condition_unmet,
    product_reply,
    shopping_request,
)

RELIABLE_READ_TOOLS = {
    "search_orders",
    "get_order",
    "check_return_eligibility",
    "get_after_sales_application",
    "list_after_sales",
    "search_after_sales_policy",
    "list_pickup_stores",
    "plan_pickup_route",
    "check_delivery_eta_and_weather",
}


def _known_service_refs(st):
    evidence = st.get("evidence", {})
    candidates = (
        (evidence.get("search_service_requests") or {}).get("data") or {}
    ).get("items", [])
    known = {str(row["id"]) for row in candidates}
    for prior_name in ("create_service_request", "create_handoff"):
        prior = (evidence.get(prior_name) or {}).get("data") or {}
        if prior.get("ticket_ref"):
            known.add(str(prior["ticket_ref"]))
    if (st.get("service_selected") or {}).get("ticket_ref"):
        known.add(st["service_selected"]["ticket_ref"])
    prior_service = (evidence.get("get_service_request") or {}).get("data") or {}
    if prior_service.get("ticket_ref"):
        known.add(prior_service["ticket_ref"])
    return known


async def decide(ctx, st):
    """Build pruned model context, call the LLM, and enforce post-decision grounding guards."""
    msgs = st["messages"]
    system = system_context(ctx.job)
    model_messages, represented = model_context.messages_for_model(msgs)
    if ctx.variant == "full":
        memory = model_context.snapshot(
            st.get("evidence", {}), st.get("observed", {}), represented
        )
        system += (
            "\n会话记忆（current_turn 为本轮读取；previous_turn 是历史结果，状态、价格和资格需重新核对；reference_only 只有定位引用）。不把历史成功或批准当作本轮的新操作授权："
            + model_context.dump(memory)
        )
    if ctx.variant == "full" and st.get("focused_product"):
        system += (
            "\n当前顾客正在咨询的在售商品引用（需通过 get_product 刷新事实）："
            + json.dumps(st["focused_product"], ensure_ascii=False)
        )
    if ctx.selected:
        system += "\n本会话固定在顾客选中的商品。直接使用本轮 check_return_eligibility 的名称、规格、数量、资格及金额回答，并结合检索条款。顾客可以直接描述问题，不用重复订单号。不要在回复中展示内部 ID。"
    model_schemas = model_context.schemas_for_model(ctx.schemas, goal=st.get('goal', ''), has_selected=bool(ctx.selected))
    request_messages = [{"role": "system", "content": system}, *model_messages]
    if st.get("needs_grounding"):
        request_messages[0]["content"] += (
            "\n本轮尚未读取要回答的服务单完整公开回复。现在必须调用 get_service_request 核对那条记录；不能把候选摘要、顾客留言或前一张工单的客服回复写成当前处理建议。无法唯一定位时只请求顾客选择。"
        )
    original_system = system_context(ctx.job)
    if ctx.variant == "full":
        original_system += "\n本案完整结果：" + model_context.dump(
            st.get("evidence", {})
        )
    before = len(
        model_context.dump(
            {
                "messages": [{"role": "system", "content": original_system}, *msgs],
                "tools": ctx.schemas,
            }
        ).encode()
    )
    after = len(
        model_context.dump(
            {"messages": request_messages, "tools": model_schemas}
        ).encode()
    )
    ctx.emit(
        "model_context",
        {
            "job_id": str(ctx.job["id"]),
            "decision": st["decisions"] + 1,
            "full_result_request_bytes": before,
            "prepared_request_bytes": after,
            "deduplicated_tool_results": len(represented),
            "tool_count": len(model_schemas),
        },
    )
    msg = await ctx.completion(request_messages, model_schemas)
    if ctx.variant == "full" and not msg.get("tool_calls"):
        evidence = st.get("evidence", {})
        known = _known_service_refs(st)
        draft = msg.get("content") or ""
        named = [ref for ref in known if ref in draft]
        fresh_service = (
            st.get("observed", {}).get("get_service_request") or {}
        ).get("data") or {}
        # Resolve only an explicit reference already supplied by an owned
        # tool result. The MCP service rechecks ownership on this read.
        if len(named) == 1 and named[0] != fresh_service.get("ticket_ref"):
            if st["tools_used"] >= 16:
                return {
                    "item_handled": True,
                    "calls": [],
                    "needs_grounding": False,
                    "reply": "本轮已经查询较多记录，还未核对这条工单的完整回复。请在服务卡中点“查看回复”继续。",
                    "decisions": st["decisions"] + 1,
                }
            value = await ctx.read_tool("get_service_request", {"ticket_ref": named[0]})
            observed = {**st.get("observed", {}), "get_service_request": value}
            reply = assistance_reply("get_service_request", value)
            ctx.emit(
                "model_grounding",
                {
                    "job_id": str(ctx.job["id"]),
                    "reason": "verify_selected_service",
                    "ticket_ref": named[0],
                },
            )
            return {
                "topic": "service",
                "selection_released": True,
                "service_selected": service_dialogue.selected(value["data"])
                if value.get("ok")
                else None,
                "observed": observed,
                "evidence": {**evidence, **observed},
                "item_handled": True,
                "calls": [],
                "needs_grounding": False,
                "reply": reply,
                "decisions": st["decisions"] + 1,
                "tools_used": st["tools_used"] + 1,
                "messages": [*msgs, {"role": "assistant", "content": reply}],
            }
        service_answer = (
            known
            and not fresh_service
            and (
                "search_service_requests" in st.get("observed", {})
                or st.get("topic") == "service"
                and not st.get("observed")
                and re.search(
                    r"服务单|工单|维修|修好|费用|客服.*回复|处理结果",
                    draft + st["goal"],
                )
            )
        )
        if service_answer:
            if (
                len(named) > 1
                or st.get("grounding_repairs", 0) >= 1
                or st["decisions"] >= 7
            ):
                reply = "找到了可能相关的服务记录，还需要选中具体记录核对客服原话。请在服务卡中点“查看回复”，不会把其他记录的答复用到这件事上。"
                return {
                    "item_handled": True,
                    "needs_grounding": False,
                    "calls": [],
                    "reply": reply,
                    "decisions": st["decisions"] + 1,
                    "messages": [*msgs, {"role": "assistant", "content": reply}],
                }
            ctx.emit(
                "model_grounding",
                {
                    "job_id": str(ctx.job["id"]),
                    "reason": "missing_service_detail",
                    "unpublished_draft": draft,
                },
            )
            return {
                "grounding_repairs": 1,
                "needs_grounding": True,
                "calls": [],
                "decisions": st["decisions"] + 1,
            }
    if (
        ctx.variant == "full"
        and not msg.get("tool_calls")
        and not st.get("observed")
        and (
            st.get("topic") == "shopping" or shopping_request(st["goal"]) is not None
        )
        and re.search(
            r"推荐|全单|单板|重锤|合成器|声卡|监听|效果器|[¥￥]",
            msg.get("content") or "",
            re.IGNORECASE,
        )
    ):
        request = st.get("shopping") or shopping_request(st["goal"]) or {}
        if request.get("keyword"):
            value = await ctx.read_tool(
                "search_products",
                {
                    "keyword": request["keyword"],
                    "max_price_cents": request.get("max_price_cents"),
                    "limit": 4,
                },
            )
            fresh = {"search_products": value}
            reply = product_reply(value, request)
            return {
                "topic": "shopping",
                "shopping": request,
                "cart_pending": {},
                "observed": fresh,
                "evidence": {**st["evidence"], **fresh},
                "reply": reply,
                "item_handled": True,
                "decisions": st["decisions"] + 1,
                "tools_used": st["tools_used"] + 1,
                "calls": [],
            }
        return {
            "reply": "要推荐本商城商品，需要先核对实际在售目录。请告诉我商品类型和大致预算。",
            "item_handled": True,
            "calls": [],
            "decisions": st["decisions"] + 1,
        }
    if ctx.variant == "full" and not msg.get("tool_calls"):
        # Only report a handoff after the tool returns a ticket in the authenticated case.
        offered = re.search(
            r"(?:转接|联系|交给|转交|转至|转入|转人工|寻求人工).{0,8}(?:人工|客服)|转人工",
            msg.get("content") or "",
        )
        requested = re.search(
            r"(?:请|麻烦|需要|要求|帮我|交给|找|转).{0,7}(?:人工|客服)",
            st["goal"],
        )
        # A conditional request is owed a ticket only once the model says it cannot
        # help; a stock "contact a person if needed" line does not meet the condition.
        owed = (
            cannot_help(msg.get("content") or "", st["goal"])
            if conditional_handoff(st["goal"])
            else offered
        )
        if (
            owed
            and requested
            and not declines_service(st["goal"])
            and not lookup_condition_unmet(st["goal"], st["observed"])
        ):
            ticket = await ctx.escalate(st["goal"])
            observed = {**st["observed"], "create_handoff": ticket}
            reply = grounded_reply("目前未取得人工工单号，请稍后重试。", observed)
            return {
                "reply": reply,
                "observed": observed,
                "evidence": {**st["evidence"], **observed},
                "item_handled": True,
                "calls": [],
                "messages": [*msgs, {"role": "assistant", "content": reply}],
                "decisions": st["decisions"] + 1,
                "tools_used": st["tools_used"] + 1,
            }
    if (
        ctx.variant == "full"
        and not msg.get("tool_calls")
        and claims_handoff(msg.get("content") or "")
        and not any(
            (st["evidence"].get(name) or {}).get("ok")
            for name in ("create_handoff", "create_service_request")
        )
    ):
        # Saying a person has the case requires a ticket that actually exists.
        msg = {
            **msg,
            "content": "目前还没有创建人工工单。如需人工处理，可以点「转人工」或直接告诉我。",
        }
    clean = {k: msg[k] for k in ["role", "content", "tool_calls"] if k in msg}
    return {
        "messages": [*msgs, clean],
        "decisions": st["decisions"] + 1,
        "calls": msg.get("tool_calls", []),
        "needs_grounding": False,
        "reply": msg.get("content") or "",
    }


def _tool_error_msg(call_id, code, message, *, retryable=None):
    error = {"code": code, "message": message}
    if retryable is not None:
        error["retryable"] = retryable
    return {
        "role": "tool",
        "tool_call_id": call_id,
        "content": json.dumps({"ok": False, "error": error}, ensure_ascii=False),
    }


async def execute(ctx, st):
    """Validate tool arguments, enforce write guards, invoke MCP tools, and update state."""
    msgs = list(st["messages"])
    facts = dict(st.get("evidence", {}))
    observed = dict(st.get("observed", {}))
    count = st["tools_used"]
    expanded_searches = list(st.get("expanded_searches", []))
    topic = st.get("topic")
    active_products = st.get("active_products")
    focused_product = st.get("focused_product")
    service_choices = st.get("service_choices") or []
    service_selected = st.get("service_selected")
    allowed_names = {t["function"]["name"] for t in ctx.schemas}

    for call in st["calls"]:
        name = call["function"]["name"]
        if count >= 16 or time.monotonic() - ctx.start >= 180:
            raise ValueError("任务工具或时间预算已达上限")
        try:
            args = json.loads(call["function"]["arguments"])
            if not isinstance(args, dict) or name not in allowed_names:
                raise ValueError("invalid tool call")
        except (ValueError, TypeError):
            msgs.append(
                _tool_error_msg(
                    call["id"],
                    "INVALID_TOOL_ARGUMENTS",
                    "工具参数必须是有效的 JSON 对象，且工具名称必须来自已发现列表。",
                    retryable=False,
                )
            )
            count += 1
            ctx.emit("protocol_error", {"code": "INVALID_TOOL_ARGUMENTS"})
            continue
        camel_dec = camel_security.check_tool_capability(
            name,
            args,
            owner=str(ctx.job.get("owner") or ""),
            record=True,
        )
        if not camel_dec.allowed:
            msgs.append(
                _tool_error_msg(
                    call["id"],
                    camel_dec.code,
                    camel_dec.reason,
                    retryable=False,
                )
            )
            count += 1
            ctx.emit("camel_blocked", {"tool": name, "code": camel_dec.code, "violations": camel_dec.violations})
            continue
        if name == "apply_cart_command":
            msgs.append(
                _tool_error_msg(
                    call["id"],
                    "CART_CUSTOMER_COMMAND_REQUIRED",
                    "购物车修改只能由已核对顾客意图的入口执行。请先明确商品和数量，不要复用旧操作。",
                )
            )
            count += 1
            continue
        if (
            name in {"create_service_request", "create_handoff"}
            and args.get("category") != "RETURN_REVIEW"
            and declines_service(st["goal"])
        ):
            msgs.append(
                _tool_error_msg(
                    call["id"],
                    "CUSTOMER_DECLINED_SERVICE",
                    "顾客当前没有同意该服务操作，请先澄清诉求。",
                )
            )
            count += 1
            continue
        if name == "append_service_message":
            prefix = re.search(
                r"补充(?:工单|说明|内容|材料)?[：:]\s*(.+)", st["goal"], re.DOTALL
            )
            if not prefix or args.get("message") != prefix.group(1):
                msgs.append(
                    _tool_error_msg(
                        call["id"],
                        "CUSTOMER_MESSAGE_REQUIRED",
                        "请顾客明确提供要补充的原话。",
                    )
                )
                count += 1
                continue
            args["message_key"] = str(ctx.job["id"])
        if name == "cancel_return_draft" and not cancels_return(st["goal"]):
            msgs.append(
                _tool_error_msg(
                    call["id"],
                    "CANCELLATION_REQUIRED",
                    "需要顾客明确表示停止退货办理。",
                )
            )
            count += 1
            continue
        if ctx.selected and name in (
            "check_return_eligibility",
            "search_after_sales_policy",
            "prepare_return_application",
        ):
            args["order_item_ref"] = ctx.selected
        if ctx.variant == "full" and name in RELIABLE_READ_TOOLS and count < 14:
            value, used = await ctx.reliable_read(name, args)
            count += used
            if (value.get("error") or {}).get("retryable"):
                observed["create_handoff"] = await ctx.escalate(
                    "商城连续两次查询失败。" + st["goal"]
                )
                facts.update(observed)
                count += 1
                if observed["create_handoff"].get("ok"):
                    observed[name] = value
                    return {
                        "observed": observed,
                        "evidence": facts,
                        "tools_used": count,
                        "reply": grounded_reply("", observed),
                        "item_handled": True,
                    }
        elif (
            ctx.variant == "full"
            and name in {"create_handoff", "create_service_request"}
            and lookup_condition_unmet(st["goal"], observed)
        ):
            # Opening a ticket is a write; the model cannot waive the customer's condition.
            value = {
                "ok": False,
                "error": {
                    "code": "HANDOFF_CONDITION_NOT_MET",
                    "message": "顾客只要求查不到时才转人工，本轮已查到结果，请直接回答，不要建单。",
                },
            }
        else:
            if ctx.variant == "full" and name == "create_handoff":
                args["case_ref"] = str(ctx.chat)
            value = await ctx.read_tool(name, args, camel_checked=True)
            count += 1
        if (
            ctx.variant == "full"
            and name == "search_service_requests"
            and value.get("ok")
            and not value["data"]["items"]
            and not args.get("cursor")
            and (
                args.get("keyword")
                or args.get("status", "ALL") != "ALL"
                or args.get("category", "ALL") != "ALL"
            )
            and name not in expanded_searches
            and count < 16
        ):
            expanded_searches.append(name)
            expanded = await ctx.read_tool("search_service_requests", {"limit": 10})
            count += 1
            if expanded.get("ok"):
                value = {
                    **expanded,
                    "search_recovery": {
                        "original_filters": args,
                        "original_total": 0,
                        "note": "原条件没有匹配；以下为本人近期候选，不代表符合原筛选条件。可按问题辨认后读取详情，或继续分页。",
                    },
                }
            ctx.emit(
                "lookup_recovery",
                {
                    "job_id": str(ctx.job["id"]),
                    "tool": name,
                    "original_filters": args,
                    "expanded_ok": expanded.get("ok", False),
                },
            )
        if name in {
            "search_service_requests",
            "get_service_request",
            "create_service_request",
            "create_handoff",
        } and value.get("ok"):
            topic = "service"
            if name == "search_service_requests":
                service_choices = value["data"]["items"][:10]
                service_selected = None
            elif value["data"].get("ticket_ref"):
                service_selected = service_dialogue.selected(value["data"])
                if name in {"create_service_request", "create_handoff"}:
                    service_choices = []
        if name in (
            "search_products",
            "compare_products",
            "browse_shopping_ideas",
            "get_product",
            "prepare_cart_addition",
        ) and value.get("ok"):
            d = value["data"]
            if name in (
                "search_products",
                "compare_products",
                "browse_shopping_ideas",
            ):
                active_products = d.get("items", [])
                focused_product = None
            else:
                p = d["product"] if name == "prepare_cart_addition" else d
                focused_product = {"id": p["id"], "name": p["name"]}
                if not active_products:
                    active_products = [p]
        if ctx.variant == "full":
            facts[name] = value
            observed[name] = value
        msgs.append(
            {
                "role": "tool",
                "tool_call_id": call["id"],
                "content": json.dumps(
                    _compact_tool_for_model(name, value), ensure_ascii=False
                ),
            }
        )
    return {
        "messages": msgs,
        "tools_used": count,
        "active_products": active_products,
        "focused_product": focused_product,
        "expanded_searches": expanded_searches,
        "service_choices": service_choices,
        "service_selected": service_selected,
        "selection_released": True
        if topic == "service"
        else st.get("selection_released", False),
        "topic": topic,
        "evidence": facts,
        "observed": observed,
    }


def _compact_product_for_model(p: dict) -> dict:
    if not isinstance(p, dict):
        return p
    variants = p.get("matching_variants") or p.get("variants") or []
    compact_vars = [
        {
            "sku": v.get("sku"),
            "label": v.get("label"),
            "price_yuan": v.get("price_yuan")
            or (f"¥{v['price_cents'] / 100:,.2f}" if isinstance(v.get("price_cents"), int) else None),
            "stock": v.get("stock"),
        }
        for v in variants[:4]
        if isinstance(v, dict)
    ]
    out = {
        "id": p.get("id"),
        "name": p.get("name"),
        "brand": p.get("brand"),
        "price_yuan": p.get("price_yuan")
        or (f"¥{p['price_cents'] / 100:,.2f}" if isinstance(p.get("price_cents"), int) else None),
        "available": p.get("available"),
        "url": p.get("url"),
        "variants": compact_vars,
    }
    return {k: v for k, v in out.items() if v is not None}


def _compact_tool_for_model(name: str, value: dict) -> dict:
    """Trim repetitive catalog boilerplate from LLM tool messages while keeping full facts for UI/grounding."""
    if not isinstance(value, dict) or not value.get("ok"):
        return value
    data = value.get("data")
    if not isinstance(data, dict):
        return value
    if name in ("search_products", "browse_shopping_ideas", "compare_products"):
        items = [_compact_product_for_model(it) for it in (data.get("items") or [])[:6]]
        return {
            "ok": True,
            "data": {
                "query": data.get("query"),
                "items": items,
                "browse_url": data.get("browse_url"),
            },
        }
    if name == "list_pickup_stores" and isinstance(data.get("stores"), list):
        return {
            "ok": True,
            "data": {
                "count": data.get("count", len(data["stores"])),
                "stores": [
                    {
                        "name": st.get("name"),
                        "city": st.get("city"),
                        "address": st.get("address"),
                        "hours": st.get("hours"),
                    }
                    for st in data["stores"][:8]
                    if isinstance(st, dict)
                ],
            },
        }
    if name == "get_product":
        compact = _compact_product_for_model(data)
        if data.get("specifications"):
            compact["specifications"] = data["specifications"][:6]
        return {"ok": True, "data": compact}
    return value


def route(ctx, st):
    """Route from decision to tool execution, grounding retry, or completion."""
    if st.get("needs_grounding"):
        return "decision"
    if not st["calls"]:
        return END
    if st["decisions"] >= 8 or time.monotonic() - ctx.start >= 180:
        raise ValueError("本任务已达到模型或时间预算")
    return "tools"
