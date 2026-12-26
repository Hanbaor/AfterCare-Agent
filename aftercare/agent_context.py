"""Deterministic entry gates and context resolution nodes for the LangGraph agent."""

import asyncio
import re

from pydantic import ValidationError

from . import item_request, service_dialogue
from .agent_grounding import grounded_reply
from .assistant_tasks import handle as handle_assistance
from .conversation import cancels_return, greeting, product_reply, shopping_request
from .entry import return_keyword
from .review import needs_review


def from_confirmation(ctx, st):
    """Return True when this turn was triggered by a verified web confirmation."""
    # Existing queued jobs used only the original system-generated text.
    ref = st.get("resume_ref")
    return bool(
        ctx.approved_ref
        or (
            ref
            and st["goal"]
            == f"网页已批准原方案 {ref}。请提交原行动，回查申请。"
        )
    )


async def load_product_context(ctx, st):
    """Resolve an explicit storefront product hint via MCP without granting write authority."""
    value = await ctx.read_tool(
        "get_product", {"product_id": ctx.product_hint["product_ids"][0]}
    )
    fresh = {"get_product": value}
    if not value.get("ok"):
        if (ctx.job.get("customer_intent") or {}).get("kind") == "handoff_request":
            return {"observed": fresh, "tools_used": 1}
        return {
            "item_handled": True,
            "reply": value.get("error", {}).get(
                "message", "这件商品暂时无法读取，请重新选择。"
            ),
            "observed": fresh,
            "tools_used": 1,
        }
    p = value["data"]
    ctx.selected = None
    variant_row = next(
        (v for v in p["variants"] if v["sku"] == ctx.product_hint.get("sku")), None
    )
    focus = {"id": p["id"], "name": p["name"]}
    ctx.emit("conversation_mode", {"topic": "shopping", "product": focus})
    return {
        "topic": "shopping",
        "selection_released": True,
        "focused_product": focus,
        "active_products": [p],
        "product_question": {
            "kind": "summary",
            "variant": variant_row["label"] if variant_row else "",
        },
        "observed": fresh,
        "evidence": {**st.get("evidence", {}), **fresh},
        "tools_used": 1,
    }


async def load_item(ctx, st):
    """Recheck eligibility and policy clauses for the customer's selected order item."""
    # Treat the browser selection as a hint. The connector rechecks the session member.
    args = {"order_item_ref": ctx.selected}
    quote, reads = await ctx.reliable_read("check_return_eligibility", args)
    fresh = {"check_return_eligibility": quote}
    if not quote.get("ok"):
        if (quote.get("error") or {}).get("retryable"):
            fresh["create_handoff"] = await ctx.escalate(
                "商城连续两次无法核验所选商品。" + st["goal"]
            )
        return {
            "observed": fresh,
            "evidence": {},
            "tools_used": reads + int("create_handoff" in fresh),
            "reply": grounded_reply(
                "现在无法核对这件商品。请从本账号的订单重新选择商品，或联系人工客服。",
                fresh,
            ),
        }
    policy = await ctx.read_tool(
        "search_after_sales_policy", {**args, "query": st["goal"][:200]}
    )
    fresh["search_after_sales_policy"] = policy
    return {
        "observed": fresh,
        "evidence": {**st.get("evidence", {}), **fresh},
        "tools_used": 2,
    }


async def handle_item(ctx, st):
    """Handle structured intents for an already-selected order item."""
    messages = [
        m
        for m in st["messages"]
        if m["role"] in ("user", "assistant") and m.get("content")
    ]
    if ctx.job.get("draft_reason_code"):
        request = item_request.ItemRequest(
            intent="draft",
            reason=st["goal"],
            reason_code=ctx.job["draft_reason_code"],
        )
    else:
        answer = await ctx.completion(
            [{"role": "system", "content": item_request.PROMPT}, *messages],
            None,
        )
        try:
            request = item_request.ItemRequest.model_validate_json(
                answer.get("content") or ""
            )
        except ValidationError:
            return {"item_handled": False, "decisions": 1}
    quote = st["observed"]["check_return_eligibility"]["data"]
    facts = dict(st["observed"])

    async def use(name, args):
        result = await ctx.read_tool(name, args)
        facts[name] = result
        return result.get("data") if result.get("ok") else None

    if request.intent == "other":
        return {"item_handled": False, "decisions": 1}
    if request.intent == "partial":
        reply = f"这个规格一共 {quote['quantity']} 件，商城目前只支持按这一项的全部数量退货。如果只想退其中一部分，我可以帮你联系人工客服。"
    elif request.intent == "service":
        await use(
            "create_service_request",
            {
                "category": request.service_category,
                "description": st["goal"][:1500],
                "order_item_ref": ctx.selected,
            },
        )
        reply = grounded_reply("暂时未取得服务单编号，请到服务记录重试。", facts)
    elif request.intent == "human":
        await use(
            "create_handoff", {"case_ref": str(ctx.chat), "issue": st["goal"][:300]}
        )
        reply = grounded_reply("暂时没有取得工单编号，请稍后重试。", facts)
    elif request.intent == "track":
        result = await use("list_after_sales", {"order_item_ref": ctx.selected})
        if result is None:
            await use(
                "create_handoff",
                {
                    "case_ref": str(ctx.chat),
                    "issue": "售后进度暂时无法核实。" + st["goal"][:180],
                },
            )
            reply = grounded_reply("暂时无法读取售后进度。", facts)
        else:
            apps = [
                r
                for r in result["applications"]
                if str(r.get("order_item_ref")) == str(ctx.selected)
            ]
            drafts = [
                r
                for r in result["pending"]
                if str(r["proposal"].get("order_item_ref")) == str(ctx.selected)
            ]
            if apps:
                reply = (
                    "；".join(
                        f"申请 {r['application_ref']}，当前状态是{r['status']}"
                        for r in apps
                    )
                    + "。"
                )
            elif drafts:
                reply = "你有一份正在处理的退货方案，可以在售后记录里查看当前状态。"
            elif result.get("partial"):
                reply = "这件商品暂未查到可核实的申请。部分历史记录没有关联到具体商品，请在售后记录中核对。"
            else:
                reply = "查过这件商品了，目前还没有退货申请或待办方案。"
    elif request.intent == "draft" and quote["eligible"]:
        if not request.reason or not any(
            request.reason in m["content"]
            for m in messages
            if m["role"] == "user"
        ):
            reply = "可以，想退这件商品是因为什么？告诉我遇到的问题，我来填写方案。"
        else:
            await use(
                "prepare_return_application",
                {
                    "order_item_ref": ctx.selected,
                    "reason_code": request.reason_code,
                    "reason": request.reason,
                },
            )
            reply = grounded_reply(
                "商城暂时没有生成方案，请重新核对该商品的售后记录。", facts
            )
    else:
        reply = grounded_reply("", facts, "退货条件")
    created = (
        facts.get("create_service_request") or facts.get("create_handoff") or {}
    ).get("data") or {}
    service_context = {}
    if created.get("ticket_ref"):
        service_context = {
            "topic": "service",
            "selection_released": True,
            "service_selected": service_dialogue.selected(created),
        }
    return {
        "reply": reply,
        "messages": [*st["messages"], {"role": "assistant", "content": reply}],
        "observed": facts,
        "evidence": {**st["evidence"], **facts},
        "item_handled": True,
        "decisions": 1,
        "tools_used": len(facts),
        **service_context,
    }


async def resume_action(ctx, st):
    """Resume an approved or in-flight action from the ledger and verify its receipt."""
    # A web decision wakes the original case. Read the ledger through MCP before any write.
    ref = st["resume_ref"]
    observed = {}

    async def verified(name, args):
        result = await ctx.read_tool(name, args)
        observed[name] = result
        return result.get("data") if result.get("ok") else None

    action = await verified("get_action", {"action_ref": ref})
    if not action:
        reply = "未能核实原行动，请联系人工核对。"
    else:
        if action["state"] in ("APPROVED", "UNKNOWN", "SUBMITTING"):
            action = (
                await verified("commit_return_application", {"action_ref": ref})
                or action
            )
        if from_confirmation(ctx, st):
            # The confirmation page can hold the same operation lease.
            # Re-read it instead of treating a concurrent submission as final.
            for _ in range(6):
                if action["state"] != "SUBMITTING":
                    break
                await asyncio.sleep(1)
                action = await verified("get_action", {"action_ref": ref}) or action
        if action["state"] == "SUCCEEDED":
            receipt = await verified(
                "get_after_sales_application",
                {"application_ref": action["application"]},
            )
            reply = (
                (
                    "申请 "
                    + action["application"]
                    + "，"
                    + receipt["status"]
                    + "。"
                )
                if receipt
                else "正在核对申请详情。"
            )
        else:
            labels = {
                "WAITING_APPROVAL": "等待本人确认",
                "CANCELLED": "草案已拒绝",
                "EXPIRED": "方案已过期",
                "REJECTED": "这份方案已停止办理",
                "SUPERSEDED": "已被新方案替代",
                "NEEDS_REVIEW": "需要人工核对",
            }
            reply = labels.get(
                action["state"], "正在核对原行动，尚无可报告的申请编号。"
            )
            if action.get("last_error"):
                reply += "。" + action["last_error"]["message"]

    return {
        "reply": reply,
        "observed": observed,
        "evidence": {**st.get("evidence", {}), **observed},
        "tools_used": len(observed),
    }


async def context_gate(ctx, st):
    """Apply deterministic safety, assistance, shopping, and return-entry gates."""
    if from_confirmation(ctx, st):
        return {}
    evidence = st.get("evidence", {})
    if (
        ctx.variant == "full"
        and ctx.job.get("customer_intent")
        and not (
            ctx.job["customer_intent"].get("kind") == "handoff_request"
            and needs_review(st["goal"])
        )
    ):
        return await handle_assistance(ctx.job, st, ctx.scope, ctx.selected, ctx.read_tool)
    if needs_review(st["goal"]):
        previous_quote = evidence.get("check_return_eligibility", {}).get("data") or {}
        item = ctx.selected or previous_quote.get("order_item_ref")
        value = await ctx.read_tool(
            "create_service_request",
            {
                "category": "RETURN_REVIEW",
                "description": st["goal"][:1500],
                "order_item_ref": item,
            },
        )
        observed = {"create_service_request": value}
        return {
            "observed": observed,
            "evidence": {**evidence, **observed},
            "reply": grounded_reply("暂时无法登记核查，请重试或联系人工。", observed),
            "item_handled": True,
            "tools_used": 1,
        }
    if ctx.variant == "full":
        assisted = await handle_assistance(
            ctx.job, st, ctx.scope, ctx.selected, ctx.read_tool
        )
        if assisted is not None:
            return assisted
    if ctx.variant == "full" and cancels_return(st["goal"]):
        last_action = (
            evidence.get("prepare_return_application", {}).get("data") or {}
        ).get("action_ref")
        fresh = {}
        reply = "好的，这次先不继续办理退货。你也可以继续咨询商品、订单或其他问题。"
        if last_action:
            result = await ctx.read_tool(
                "cancel_return_draft", {"action_ref": last_action}
            )
            fresh["cancel_return_draft"] = result
            a = result.get("data") or {}
            if a.get("state") == "CANCELLED":
                reply = "好的，当前退货方案已撤回，不会继续提交。"
            elif a.get("state") in ("SUBMITTING", "UNKNOWN", "NEEDS_REVIEW"):
                reply = "我会停止新的退货办理，但原提交结果仍在核对，不能直接当作已撤销。请查看原售后记录或联系人工核查。"
            elif a.get("state") == "SUCCEEDED":
                reply = "这份退货申请已经登记，聊天中停止办理不能撤销商城申请。请在售后记录查看商家状态，或联系人工处理。"
            elif not result.get("ok"):
                reply = "当前方案状态暂时未能核实，不能承诺已撤回。请查看原售后记录。"
        ctx.emit("conversation_mode", {"topic": "general", "reason": "return_cancelled"})
        return {
            "topic": "general",
            "shopping": {},
            "selection_released": True,
            "reply": reply,
            "observed": fresh,
            "item_handled": True,
            "tools_used": len(fresh),
            "messages": [
                *st["messages"],
                {"role": "assistant", "content": reply},
            ],
        }
    if ctx.variant == "full" and greeting(st["goal"]):
        return {
            "reply": "你好，我可以帮你选购商城在售商品、查询订单、办理售后或联系人工。你现在想了解什么？",
            "item_handled": True,
        }
    detail_hint = re.search(r"商品\s*(\d{1,12})\s*的?(?:规格|库存|详情)", st["goal"])
    if ctx.variant == "full" and detail_hint:
        value = await ctx.read_tool(
            "get_product", {"product_id": int(detail_hint.group(1))}
        )
        fresh = {"get_product": value}
        ctx.emit("conversation_mode", {"topic": "shopping"})
        return {
            "topic": "shopping",
            "selection_released": True,
            "observed": fresh,
            "focused_product": {
                "id": value["data"]["id"],
                "name": value["data"]["name"],
            }
            if value.get("ok")
            else None,
            "product_question": {},
            "active_products": st.get("active_products")
            or ([value["data"]] if value.get("ok") else []),
            "evidence": {**evidence, **fresh},
            "reply": grounded_reply(
                "暂时无法核实这个商品，可能已下架或不属于当前商城。", fresh
            ),
            "item_handled": True,
            "tools_used": 1,
        }
    request = (
        shopping_request(
            st["goal"],
            st.get("shopping") if st.get("topic") == "shopping" else None,
        )
        if ctx.variant == "full"
        else None
    )
    # Recover shopping context only from previous user text, never unverified model recommendations.
    if (
        (request is None or not request.get("keyword"))
        and ctx.variant == "full"
        and re.search(r"这些.*(?:有|卖)|你们商城有|店里有", st["goal"])
    ):
        for message in reversed(st["messages"][:-1]):
            if message.get("role") == "user":
                prior = shopping_request(message.get("content", ""))
                if prior and prior.get("keyword"):
                    request = shopping_request(st["goal"], prior)
                    break
    if request is not None:
        ctx.emit("conversation_mode", {"topic": "shopping"})
        fresh = {}
        if request.get("declined"):
            reply = "好的，先不继续推荐这类商品。想换个方向的话，告诉我想看什么就行。"
        elif request["keyword"]:
            value = await ctx.read_tool(
                "search_products",
                {
                    "keyword": request["keyword"],
                    "max_price_cents": request.get("max_price_cents"),
                    "limit": 4,
                },
            )
            fresh["search_products"] = value
            reply = product_reply(value, request)
            if re.search(r"这些.*有|你们商城有", st["goal"]) and not evidence.get(
                "search_products"
            ):
                reply = (
                    "前面提到的品牌型号没有商城查询证据支持，不能当作本店在售商品。下面重新核对实际目录。\n\n"
                    + reply
                )
        else:
            if request.get("browse"):
                value = await ctx.read_tool(
                    "browse_shopping_ideas",
                    {"max_price_cents": request.get("max_price_cents")},
                )
                fresh["browse_shopping_ideas"] = value
                if value.get("ok") and value["data"]["items"]:
                    reply = "还没想好买什么也没关系。我先从商城当前在售的几个类别中各找了一款，方便你看看方向。你是想给自己用，还是挑礼物？也可以直接告诉我预算。"
                elif value.get("ok"):
                    reply = "这次按预算核对的几个类别暂时没找到合适的在售规格。你想先看哪类商品？我再按具体类别查。"
                else:
                    reply = "可以一起挑。当前商品目录暂时没有读到，不能据此判断缺货。你想给自己用还是送人？"
            else:
                reply = "可以，预算和用途我会一起考虑。你想先看哪类乐器或设备？比如吉他与贝斯、键盘与合成器、管弦与打击乐、录音音频与效果器，或琴弦配件。"

        return {
            "topic": "shopping",
            "selection_released": True,
            "active_products": (
                fresh.get(
                    "search_products", fresh.get("browse_shopping_ideas", {})
                ).get("data")
                or {}
            ).get("items", []),
            "shopping": request,
            "focused_product": None,
            "product_question": {},
            "cart_pending": {},
            "observed": fresh,
            "evidence": {**evidence, **fresh},
            "reply": reply,
            "item_handled": True,
            "tools_used": len(fresh),
            "messages": [
                *st["messages"],
                {"role": "assistant", "content": reply},
            ],
        }
    service = (
        evidence.get("create_service_request", {}).get("data")
        or evidence.get("create_handoff", {}).get("data")
        or {}
    )
    last = evidence.get("prepare_return_application", {}).get("data") or {}
    # A completed application is re-read for follow-up questions, never inferred from chat prose.
    if last.get("action_ref") and re.search(
        r"进度|状态|退了吗|退了|到账|退款|提交了吗|给我退|处理了吗|审核",
        st["goal"],
    ):
        action = await ctx.read_tool("get_action", {"action_ref": last["action_ref"]})
        a = action.get("data") or {}
        if a.get("state") == "SUCCEEDED":
            receipt = await ctx.read_tool(
                "get_after_sales_application",
                {"application_ref": a["application"]},
            )
            observed = {
                "get_action": action,
                "get_after_sales_application": receipt,
            }
            return {
                "observed": observed,
                "evidence": {**evidence, **observed},
                "reply": grounded_reply(
                    "申请已登记，暂时无法核实最新处理进度，请到售后记录重试。",
                    observed,
                ),
                "item_handled": True,
                "tools_used": 2,
            }
    keyword = return_keyword(st["goal"])
    if (
        ctx.variant == "full"
        and keyword is not None
        and not ctx.selected
        and (
            not last
            or last.get("state") in {"CANCELLED", "EXPIRED", "SUPERSEDED", "REJECTED"}
            or st.get("selection_released")
        )
        and (not service or st.get("selection_released"))
        and (
            not evidence.get("check_return_eligibility")
            or st.get("selection_released")
        )
    ):
        fresh = {}
        if keyword:
            result = await ctx.read_tool("search_orders", {"keyword": keyword})
            fresh["search_orders"] = result
            if not result.get("ok"):
                reply = "订单暂时没有查到结果，请点「选择订单」重试，或联系人工客服。"
            elif not result.get("data"):
                reply = f"按“{keyword}”搜索，没有找到匹配的本人订单。请核对商品名称，或点「选择订单」查看已购商品。"
            else:
                reply = f"找到 {len(result['data'])} 笔与“{keyword}”匹配的本人订单。请点「选择订单」选中要退的具体商品，再填写原因。"
        else:
            reply = "可以先帮你找到要退的商品。请点「选择订单」，选中对应商品后填写退货原因；核对并确认申请后才会提交。"
        ctx.emit("service_entry", {"kind": "return", "keyword": keyword})
        return {
            "item_handled": True,
            "topic": "after_sales",
            "shopping": {},
            "reply": reply,
            "observed": fresh,
            "evidence": {**evidence, **fresh},
            "tools_used": len(fresh),
            "messages": [
                *st["messages"],
                {"role": "assistant", "content": reply},
            ],
        }
    return {}
