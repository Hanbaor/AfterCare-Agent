"""Interpret customer language only. MCP owns every order fact, reason receipt and permission."""

from typing import Literal
from pydantic import Field, model_validator
from .contracts import StrictModel, ReasonCode


class ItemRequest(StrictModel):
    intent: Literal["consult", "draft", "track", "human", "partial", "service", "other"]
    reason: str = Field(default="", max_length=200)
    reason_code: ReasonCode = "OTHER"
    service_category: Literal[
        "GENERAL", "ORDER", "DELIVERY", "EXCHANGE", "REPAIR", "INVOICE", "COMPLAINT"
    ] = "GENERAL"

    @model_validator(mode="before")
    @classmethod
    def unused_fields(cls, data):
        if not isinstance(data, dict):
            return data
        values = dict(data)
        if values.get("reason") is None:
            values.pop("reason", None)
        if values.get("reason_code") is None and values.get("intent") != "draft":
            values.pop("reason_code", None)
        if values.get("service_category") is None and values.get("intent") != "service":
            values.pop("service_category", None)
        return values


PROMPT = """你只负责理解已选定订单商品的顾客请求。输出 JSON 对象，必须含 intent、reason、reason_code，可附 service_category。
intent 可选 consult（只咨询资格、金额、退货条件或数量），draft（明确要求实际办理退货、出方案），track（查售后进度），human（明确转人工），partial（只退其中几件），other（其他问题、改选商品等）。
根据最后一条顾客消息判断当前意图。不要把“能退吗”“先别申请”判成 draft。若明确“帮我退”“发起退货”则为 draft，不需要再请求确认。若只退部分数量必须为 partial；改选商品或商品有歧义才选 other。
reason 必须逐字摘录顾客最近描述的实际原因，可以来自同一会话的前一条。没有具体原因则留空。reason_code 仅用 QUALITY、WRONG_ITEM、UNWANTED、OTHER。不要提供商品事实或办理结果。"""

PROMPT += "\n明确要求登记维修、换货、订单、配送、发票咨询或投诉，intent 用 service，service_category 分别为 REPAIR、EXCHANGE、ORDER、DELIVERY、INVOICE、COMPLAINT。只询问政策、费用或是否支持时用 other，不自动登记。明确服务种类时不要只用 human。这只是受理咨询，不能宣称已执行维修、换货、开票。"
