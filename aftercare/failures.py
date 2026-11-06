"""Safe failure descriptions grounded in completed tool calls; never expose exception text."""

import httpx

from .db import db


def leaves(exc):
    if isinstance(exc, BaseExceptionGroup):
        return [v for child in exc.exceptions for v in leaves(child)]
    return [exc]


def describe(exc, job):
    errors = leaves(exc)
    kinds = sorted({type(e).__name__ for e in errors})
    if any(isinstance(e, (TimeoutError, httpx.TimeoutException)) for e in errors):
        code, explanation = "UPSTREAM_TIMEOUT", "这次智能客服响应超时了"
    elif "ModelRateLimited" in kinds:
        limited = next(e for e in errors if type(e).__name__ == "ModelRateLimited")
        if getattr(limited, "source", "provider") == "local_queue":
            code, explanation = "MODEL_QUEUE_BUSY", "本地智能客服调用队列暂时繁忙"
        else:
            code, explanation = "MODEL_RATE_LIMIT", "智能回复暂时受模型服务限流影响，当前未能继续处理"
    elif any(isinstance(e, ValueError) and "预算" in str(e) for e in errors):
        code, explanation = "MODEL_BUDGET", "智能客服本次可用额度或执行时间已用完"
    else:
        code, explanation = "SERVICE_FAILURE", "这次客服处理出现异常"
    with db() as c:
        rows = c.execute(
            """SELECT body FROM event WHERE chat=%s AND kind='tool' AND created >=
            (SELECT created FROM job WHERE id=%s) ORDER BY id""",
            (job["chat"], job["id"]),
        ).fetchall()
    observations = {r["body"].get("name"): r["body"].get("result", {}) for r in rows}
    # A failed language response must not erase a successful/uncertain write.
    action = observations.get("commit_return_application", {}).get("data") or {}
    if action.get("state") == "SUCCEEDED":
        message = (
            "退货申请已登记，编号 "
            + str(action["application"])
            + "。后续回复暂时中断，请到售后记录查询商家状态，无需重复申请；这不代表已退款。"
        )
    elif action.get("state") in ("UNKNOWN", "SUBMITTING", "NEEDS_REVIEW"):
        message = "提交结果正在核对，请勿重新申请。可在售后记录查看原申请进度，或联系人工核查。"
    else:
        message = explanation + "。"
        searches = observations.get("search_orders", {})
        if searches.get("ok") and searches.get("data") == []:
            message += (
                "本次搜索条件下没有找到匹配订单，可以在「我的订单」选中商品再联系客服。"
            )
        elif (observations.get("prepare_return_application", {}).get("data") or {}).get(
            "state"
        ) == "WAITING_APPROVAL":
            message += "退货方案已保存，可以打开上方确认页核对。"
        else:
            message += "目前不能据此判断订单资格或退款结果。"
        message += "可以点「选择订单」继续自助售后，或点「转人工」保留问题。"
    limited = next((e for e in errors if type(e).__name__ == "ModelRateLimited"), None)
    return {"message": message, "code": code, "exception_types": kinds,
            "source": getattr(limited, "source", None),
            "retry_at": getattr(limited, "retry_at", None),
            "limit_type": getattr(limited, "limit_type", None)}
