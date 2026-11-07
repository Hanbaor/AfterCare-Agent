"""Paged customer records, with independent merchant/application and task streams."""

import base64
import hashlib
import json
from datetime import datetime
from uuid import UUID

from .commerce import Shop
from .contracts import BusinessError
from .db import db

STATES = ("all", "todo", "progress", "done")


def tasks(s, keyword, status, order, before, limit, keyword_order=None):
    clauses = [
        "owner=%s",
        "shop=%s",
        "member=%s",
        "state NOT IN ('SUCCEEDED','SUPERSEDED')",
    ]
    args = [s.owner, s.shop, s.member]
    if order:
        clauses.append("proposal->>'order_ref'=%s")
        args.append(order)
    if keyword:
        like = (
            "%" + keyword.replace("=", "==").replace("%", "=%").replace("_", "=_") + "%"
        )
        clauses.append(
            "(proposal->>'title' ILIKE %s ESCAPE '=' OR proposal->>'sku' ILIKE %s ESCAPE '=' OR proposal->>'order_ref' ILIKE %s ESCAPE '=' OR id::text ILIKE %s ESCAPE '=' OR proposal->>'order_ref'=%s)"
        )
        args += [like] * 4 + [keyword_order]
    base = (
        "WITH scoped AS (SELECT *,CASE WHEN state IN ('WAITING_APPROVAL','APPROVED') AND expires<=now() THEN 'EXPIRED' ELSE state END phase FROM action WHERE "
        + " AND ".join(clauses)
        + ") "
    )
    conditions, selected = ["true"], list(args)
    groups = {
        "todo": ("WAITING_APPROVAL",),
        "progress": ("APPROVED", "SUBMITTING", "UNKNOWN", "NEEDS_REVIEW"),
        "done": ("REJECTED", "EXPIRED", "CANCELLED"),
    }
    if status == "progress":
        conditions.append("phase<>ALL(%s)")
        selected.append([*groups["todo"], *groups["done"]])
    elif status != "all":
        conditions.append("phase=ANY(%s)")
        selected.append(list(groups[status]))
    if before:
        conditions.append("(created,id)<(%s,%s)")
        selected.extend(before)
    with db() as c:
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        totals = c.execute(
            base + "SELECT phase,count(*) n FROM scoped GROUP BY phase", args
        ).fetchall()
        counts = dict.fromkeys(STATES, 0)
        for r in totals:
            group = next((k for k, v in groups.items() if r["phase"] in v), "progress")
            counts[group] += r["n"]
            counts["all"] += r["n"]
        rows = c.execute(
            base
            + "SELECT * FROM scoped WHERE "
            + " AND ".join(conditions)
            + " ORDER BY created DESC,id DESC LIMIT %s",
            [*selected, limit + 1],
        ).fetchall()
    visible = rows[:limit]
    fields = (
        "order_ref",
        "order_item_ref",
        "title",
        "sku",
        "variant_label",
        "quantity",
        "amount_cents",
    )
    return {
        "items": [
            {
                "action_ref": str(r["id"]),
                "state": r["phase"],
                "version": r["version"],
                "created": r["created"],
                "expires": r["expires"],
                "last_error": r.get("last_error"),
                "proposal": {k: r["proposal"].get(k) for k in fields},
            }
            for r in visible
        ],
        "counts": counts,
        "total": counts[status],
        "next_key": [visible[-1]["created"].isoformat(), str(visible[-1]["id"])]
        if len(rows) > limit
        else None,
    }


def page(
    s,
    kind="applications",
    keyword="",
    status="all",
    cursor=None,
    limit=20,
    order_ref=None,
):
    if (
        kind not in {"applications", "tasks"}
        or status not in STATES
        or not 1 <= limit <= 50
        or len(keyword) > 80
    ):
        raise BusinessError("INVALID_ARGUMENT", "请核对售后查询条件")
    keyword = keyword.strip()
    if order_ref:
        order_ref = Shop.key(order_ref)
        if s.shop == "mall" and not order_ref.isdecimal():
            order_ref = Shop(s).order(order_ref)["order_ref"]
    identity = hashlib.sha256(
        json.dumps(
            [s.owner, s.shop, s.member, kind, keyword, status, order_ref],
            ensure_ascii=False,
        ).encode()
    ).hexdigest()
    before = None
    if cursor:
        try:
            if len(cursor) > 1024:
                raise ValueError()
            value = json.loads(base64.b64decode(cursor, altchars=b"-_", validate=True))
            if set(value) != {"query", "key"} or value["query"] != identity:
                raise ValueError()
            if kind == "applications":
                before = int(value["key"])
                if not 1 <= before <= 9223372036854775807:
                    raise ValueError()
            else:
                if not isinstance(value["key"], list) or len(value["key"]) != 2:
                    raise ValueError()
                stamp = datetime.fromisoformat(value["key"][0])
                if stamp.tzinfo is None:
                    raise ValueError()
                before = (stamp, UUID(value["key"][1]))
        except (ValueError, TypeError, KeyError, IndexError, UnicodeError) as exc:
            raise BusinessError(
                "INVALID_CURSOR", "分页标记与本次查询不匹配，请刷新记录"
            ) from exc
    if kind == "applications":
        result = Shop(s).application_page(keyword, status, before, limit, order_ref)
        key = result.pop("next_before", None)
        ordering = "application_ref_desc"
    else:
        result = tasks(s, keyword, status, order_ref, before, limit)
        # Task IDs, product names and internal order references are local facts.
        # Resolve a displayed mall order number only when local search has no match.
        if (
            result["counts"]["all"] == 0
            and s.shop == "mall"
            and len(keyword) >= 5
            and keyword.isascii()
            and any(ch.isdigit() for ch in keyword)
            and all(ch.isalnum() or ch == "-" for ch in keyword)
        ):
            matches = [
                row
                for row in Shop(s).search(keyword=keyword)
                if row["order_sn"] == keyword
            ]
            if len(matches) == 1:
                result = tasks(
                    s,
                    keyword,
                    status,
                    order_ref,
                    before,
                    limit,
                    matches[0]["order_ref"],
                )
        key = result.pop("next_key")
        ordering = "created_desc"
    result.update(
        kind=kind,
        query=keyword,
        status=status,
        page_size=limit,
        order=ordering,
        next_cursor=base64.urlsafe_b64encode(
            json.dumps({"query": identity, "key": key}).encode()
        ).decode()
        if key
        else None,
    )
    return result
