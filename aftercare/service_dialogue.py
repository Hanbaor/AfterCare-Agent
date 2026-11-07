"""Resolve explicit references to displayed service records; never infer a new subject."""

import re
from .conversation import chinese_number

# Only complete selection/follow-up utterances use the fast path. A named product,
# a correction, a new request, or a possible write stays with the normal Agent.
ORDINAL = re.compile(
    r"(?:请|麻烦)?(?:帮我)?(?:查看|查询|看看|看|查|选)?(?:一下)?第([一二两三四五六七八九十0-9]{1,2})"
    r"(?:个|条|笔)(?:服务单|工单|服务记录|记录)?(?:的)?(?:回复|进度|状态|处理结果)?(?:呢|吧|怎么样|到哪了)?"
)
FOLLOWUP = re.compile(
    r"(?:请问|请|麻烦)?(?:帮我)?(?:查一下|看一下|查查|看看|查询|查看)?"
    r"(?:刚才(?:选的|那条|那个)|这(?:个|条|笔)?|那(?:个|条|笔)?|它)"
    r"(?:服务单|工单|服务记录|记录|问题|维修)?(?:的)?"
    r"(?:现在|目前|后来)?(?:有(?:新)?回复了吗|有(?:新)?回复吗|还有回复吗|回复是什么|"
    r"回复|进度|状态|处理结果|处理到哪了|到哪了|怎么样了|处理完了吗|修好了吗)"
)


def reference(text, state):
    text = text.strip().rstrip("。！!？? \n")
    listing = re.fullmatch(
        r"(?:请|麻烦)?(?:帮我)?(?:列出|查看|看看|查询)(?:一下)?(?:我的|我|本人)?"
        r"(?:全部|所有)?(维修|换货|配送|发票|投诉)?(?:服务记录|工单|服务单)(?:列表)?",
        text,
    )
    if listing:
        category = {
            "维修": "REPAIR",
            "换货": "EXCHANGE",
            "配送": "DELIVERY",
            "发票": "INVOICE",
            "投诉": "COMPLAINT",
        }.get(listing.group(1), "ALL")
        return {"kind": "service_list", "category": category}
    if state.get("topic") != "service":
        return None
    match = ORDINAL.fullmatch(text)
    if match:
        index = (chinese_number(match.group(1)) or 0) - 1
        rows = state.get("service_choices") or []
        if 0 <= index < len(rows):
            return {"kind": "service_status", "record_ref": rows[index]["id"]}
        if rows:
            return {
                "message": "当前展示的服务记录中没有这一项，请点对应记录的“查看回复”，或打开完整服务记录继续查找。"
            }
        return None
    selected = state.get("service_selected") or {}
    if selected.get("ticket_ref") and FOLLOWUP.fullmatch(text):
        return {"kind": "service_status", "record_ref": selected["ticket_ref"]}
    return None


def selected(data):
    return {"ticket_ref": str(data["ticket_ref"]), "subject": data.get("subject", "")}
