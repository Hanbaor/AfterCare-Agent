"""Scoped full-history search with stable creation-order cursors."""

import base64
import hashlib
import json
from datetime import datetime
from typing import Literal
from uuid import UUID

from psycopg.errors import QueryCanceled

from .contracts import BusinessError
from .db import db
from .service_cases import CATEGORIES

Status = Literal["ALL", "OPEN", "IN_PROGRESS", "RESOLVED"]


def page(
    s,
    *,
    keyword="",
    status="ALL",
    category="ALL",
    cursor=None,
    limit=20,
    shop=None,
    owner=None,
):
    keyword = keyword.strip()
    if (
        status not in {"ALL", "OPEN", "IN_PROGRESS", "RESOLVED"}
        or category not in {"ALL", *CATEGORIES}
        or not 1 <= limit <= 50
        or len(keyword) > 80
    ):
        raise BusinessError("INVALID_ARGUMENT", "请核对工单筛选条件")
    if s is not None:
        owner, shop = s.owner, s.shop
    identity = hashlib.sha256(
        json.dumps(
            [owner, shop, keyword, status, category], ensure_ascii=False
        ).encode()
    ).hexdigest()
    before = None
    if cursor:
        try:
            if len(cursor) > 1024:
                raise ValueError()
            value = json.loads(base64.b64decode(cursor, altchars=b"-_", validate=True))
            if set(value) != {"at", "id", "query"} or value["query"] != identity:
                raise ValueError()
            when = datetime.fromisoformat(value["at"])
            if when.tzinfo is None:
                raise ValueError()
            before = (when, UUID(value["id"]))
        except (ValueError, TypeError, KeyError, UnicodeError) as exc:
            raise BusinessError(
                "INVALID_CURSOR", "筛选条件已变化或分页标记无效，请刷新列表"
            ) from exc
    conditions, params = ["true"], []
    for column, value in (
        ("owner", owner),
        ("shop", shop),
        ("category", None if category == "ALL" else category),
    ):
        if value is not None:
            conditions.append("t." + column + "=%s")
            params.append(value)
    if keyword:
        pattern = (
            "%"
            + keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            + "%"
        )
        conditions.append(
            "(t.subject ILIKE %s OR t.id::text ILIKE %s OR EXISTS (SELECT 1 FROM ticket_message m WHERE m.ticket=t.id AND m.body ILIKE %s))"
        )
        params += [pattern, pattern, pattern]
    base = " AND ".join(conditions)
    selected = base
    selected_params = list(params)
    if status == "IN_PROGRESS":
        selected += " AND t.status IN ('IN_PROGRESS','IN_REVIEW')"
    elif status != "ALL":
        selected += " AND t.status=%s"
        selected_params.append(status)
    if before:
        selected += " AND (t.created,t.id)<(%s,%s)"
        selected_params += list(before)
    fields = "t.id,t.subject,t.status,t.category,t.version,t.created,t.updated,t.review_decision,t.item"
    if s is None:
        fields += ",t.owner,t.shop"
    try:
        with db() as c:
            c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            c.execute("SET LOCAL statement_timeout='5s'")
            counted = c.execute(
                "SELECT t.status,count(*) n FROM ticket t WHERE "
                + base
                + " GROUP BY t.status",
                params,
            ).fetchall()
            rows = c.execute(
                "SELECT "
                + fields
                + ",last.role latest_role,last.preview latest_message,last.created latest_message_at FROM ticket t "
                "LEFT JOIN LATERAL (SELECT role,left(body,140) preview,created FROM ticket_message WHERE ticket=t.id ORDER BY id DESC LIMIT 1) last ON true "
                "WHERE " + selected + " ORDER BY t.created DESC,t.id DESC LIMIT %s",
                [*selected_params, limit + 1],
            ).fetchall()
    except QueryCanceled as exc:
        raise BusinessError(
            "SEARCH_BUSY", "此次查询耗时较长，请缩短关键词范围或选择服务类型后重试"
        ) from exc
    counts = {key: 0 for key in ("OPEN", "IN_PROGRESS", "RESOLVED")}
    counts.update({r["status"]: r["n"] for r in counted})
    counts["ALL"] = sum(counts.values())
    visible = rows[:limit]
    next_cursor = None
    if len(rows) > limit:
        last = visible[-1]
        next_cursor = base64.urlsafe_b64encode(
            json.dumps(
                {
                    "at": last["created"].isoformat(),
                    "id": str(last["id"]),
                    "query": identity,
                }
            ).encode()
        ).decode()
    return {
        "items": visible,
        "counts": counts,
        "total": (counts.get("IN_PROGRESS", 0) + counts.get("IN_REVIEW", 0)) if status == "IN_PROGRESS" else counts[status],
        "next_cursor": next_cursor,
        "page_size": limit,
        "order": "created_desc",
        "query": keyword,
        "status": status,
        "category": category,
    }
