"""Authoritative tool-evidence rendering and reply grounding helpers."""

import re

from . import model_context
from .assistant_tasks import reply_for as assistance_reply
from .conversation import product_reply


def compact_evidence(evidence):
    return model_context.snapshot(evidence)


def grounded_reply(text, evidence, item_question=""):
    def data(name):
        r = evidence.get(name, {})
        return r.get("data") if r.get("ok") else None

    # A ticket opened this turn outranks any other result: the customer needs its number.
    service = data("create_service_request")
    if service:
        if service.get("category") == "RETURN_REVIEW":
            return (
                service["review_message"]
                + " 人工核查工单 "
                + str(service["ticket_ref"])
                + "。"
            )
        return (
            "服务诉求已登记，工单号 "
            + str(service["ticket_ref"])
            + "，等待客服处理。可以在「服务记录」补充说明、查看回复；登记不代表换货、维修、开票或退款已经完成。"
        )
    handoff = data("create_handoff")
    if handoff and handoff.get("ticket_ref"):
        return (
            "已转交人工客服，工单号 "
            + handoff["ticket_ref"]
            + "。客服可以看到本次已核对的情况，你可以在售后记录查看进度。"
        )
    for name in (
        "compare_products",
        "get_cart",
        "prepare_cart_addition",
        "get_order_service_status",
        "append_service_message",
    ):
        if evidence.get(name):
            return assistance_reply(name, evidence[name])
    if data("search_products"):
        return product_reply(evidence["search_products"], {})
    if data("browse_shopping_ideas"):
        return product_reply(evidence["browse_shopping_ideas"], {})
    if data("get_product"):
        p = data("get_product")
        specs = "、".join(v["label"] for v in p["variants"]) or "待核实"
        return f"商城商品：{p['name']}。规格：{specs}。价格与库存请核对下方实时商品卡，未提供的性能参数不能推断。"
    if data("get_service_request"):
        return assistance_reply("get_service_request", evidence["get_service_request"])
    done = data("commit_return_application")
    action = data("prepare_return_application")
    if done and done.get("state") == "SUCCEEDED":
        receipt = data("get_after_sales_application")
        return (
            "退货申请已登记，申请编号 "
            + str(done["application"])
            + (
                "，当前状态：" + receipt["status"]
                if receipt
                else "，当前商家处理状态尚未核实"
            )
            + "。这不是退款到账通知，请等待商家处理，无需重复提交。"
        )
    if done and done.get("state") in ("UNKNOWN", "SUBMITTING", "NEEDS_REVIEW"):
        return "正在核对原行动的商城结果。请在「售后记录」查看进度。"
    if action and action.get("state") == "HUMAN_REVIEW":
        return action["message"] + " 工单号 " + action["ticket_ref"] + "。"
    if action and action.get("state") == "WAITING_APPROVAL":
        p = action["proposal"]
        return f"已为 {p['title']}（{p.get('variant_label') or p['sku']}）准备整项退货方案，共 {p['quantity']} 件，参考金额 {p['amount_cents'] // 100}.{p['amount_cents'] % 100:02d} 元。请在本人确认页核对：{action['confirmation_url']}"
    application = data("get_after_sales_application")
    if application:
        return f"申请 {application['application_ref']}，{application['title']}，当前状态是{application['status']}。申请已登记，无需重复提交；商城处理状态不代表退款已到账。"
    sales = data("list_after_sales")
    if sales and sales.get("applications"):
        return (
            "\n".join(
                f"申请 {row['application_ref']} · {row['title']} · {row['status']}"
                for row in sales["applications"]
            )
            + "\n已有申请可以继续查询进度。"
        )
    quote = data("check_return_eligibility")
    if (
        item_question
        and quote
        and set(evidence)
        <= {
            "check_return_eligibility",
            "search_after_sales_policy",
            "get_order",
            "search_orders",
            "get_shop_capabilities",
        }
        and re.search(
            r"退|条件|资格|多少|数量|金额|几件|几台|[¥￥元]", item_question + text
        )
    ):
        # The connector reports the whole-line amount. Never multiply it by quantity again.
        amount = quote["amount_cents"]
        verdict = {
            "ELIGIBLE": "这件商品目前可以申请整项退货。",
            "NOT_RECEIVED": "这笔订单还不满足已收货条件。",
            "OUTSIDE_WINDOW": "这件商品已超出商城的退货期限。",
            "ALREADY_EXISTS": "这件商品已有售后申请，可以在售后记录查看进度。",
            "LEGACY_REVIEW": "这笔订单有历史售后记录，需要人工核对。",
        }.get(quote["decision"], "商城目前未开放这件商品的整项退货。")
        reply = (
            f"你买的{quote['title']}（{quote.get('variant_label') or quote['sku']}）共 {quote['quantity']} 件，"
            f"这一项合计的参考金额是 {amount // 100}.{amount % 100:02d} 元。{verdict}"
        )
        policies = data("search_after_sales_policy") or []
        if policies:
            top = policies[0]
            reply += f"\n\n《{top['title']}》{top['clause']}（{top['version']}）规定：“{top['body']}”"
        if quote["eligible"]:
            reply += "\n\n如需办理，请回复“帮我申请退货”。你可以在确认页核对商品、原因和金额。"
        return reply
    if set(evidence) == {"search_orders"} and evidence["search_orders"].get("ok"):
        rows = evidence["search_orders"].get("data") or []
        if not rows:
            return "按本次搜索条件，没有找到匹配的本人订单。你可以换个商品关键词，或在「我的订单」选择商品后点联系客服；这不表示你没有买过。"
        return (
            "本页找到 "
            + str(len(rows))
            + " 笔匹配的本人订单：\n"
            + "\n".join(
                "订单 " + row["order_sn"] + " · " + row["status"] for row in rows
            )
            + "\n请从下方订单卡片选择要咨询的商品。还需要核对具体商品项及售后条件，才能办理申请。"
        )
    if re.search(r"https?://", text):
        candidates = data("search_orders") or []
        return (
            "当前没有可确认的退货方案。请核对订单和商品项，再告诉我退货原因。"
            + " ".join(o["order_sn"] for o in candidates[:5])
        )
    return text
