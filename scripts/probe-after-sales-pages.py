"""Read-only full pagination/ownership check of mall, independent reference and task history."""

import asyncio
import json
import sys
from datetime import datetime, timezone

from aftercare.config import ROOT
from aftercare.db import db, scope
from aftercare.client import call
from aftercare.after_sales_query import page

sys.path.insert(0, str(ROOT / "scripts"))
from verify_dsh import dsh, TRACE

report = {
    "status": "running",
    "type": "real MCP/merchant/reference/PG reads; no model; existing demo records",
    "streams": [],
}
all_rows = {}
for shop in ("mall", "reference"):
    s = scope("demo6", shop)
    for kind in ("applications", "tasks"):
        rows, cursor, total, count = [], None, None, 0
        while True:
            result = asyncio.run(
                call(
                    "demo6",
                    shop,
                    "search_after_sales_records",
                    {"kind": kind, "limit": 50, "cursor": cursor},
                )
            )
            assert result["ok"], result.get("error")
            data = result["data"]
            total = data["total"] if total is None else total
            assert data["total"] == total
            rows.extend(data["items"])
            cursor = data["next_cursor"]
            count += 1
            if not cursor:
                break
            assert count <= 100
        key = "application_ref" if kind == "applications" else "action_ref"
        assert len(rows) == total == len({r[key] for r in rows})
        if rows:
            exact = page(s, kind=kind, keyword=rows[-1][key], limit=50)
            matches = list(exact["items"])
            while exact["next_cursor"]:
                exact = page(
                    s,
                    kind=kind,
                    keyword=rows[-1][key],
                    limit=50,
                    cursor=exact["next_cursor"],
                )
                matches.extend(exact["items"])
            assert any(r[key] == rows[-1][key] for r in matches)
        wild = page(s, kind=kind, keyword="%_", limit=50)
        assert wild["total"] == 0
        first = page(s, kind=kind, limit=2)
        if first["next_cursor"]:
            forbidden = asyncio.run(
                call(
                    "demo2",
                    shop,
                    "search_after_sales_records",
                    {"kind": kind, "cursor": first["next_cursor"], "limit": 2},
                )
            )
            assert (
                not forbidden["ok"] and forbidden["error"]["code"] == "INVALID_CURSOR"
            )
        for status in ("todo", "progress", "done"):
            filtered = page(s, kind=kind, status=status, limit=50)
            assert filtered["total"] == data["counts"][status]
        if kind == "tasks":
            assert all(
                r["state"] != "WAITING_APPROVAL"
                or datetime.fromisoformat(r["expires"]) > datetime.now(timezone.utc)
                for r in rows
            )
        report["streams"].append(
            {
                "shop": shop,
                "kind": kind,
                "rows": total,
                "pages": count,
                "unique": True,
                "counts": data["counts"],
            }
        )
        all_rows[shop + ":" + kind] = rows

with db() as c:
    expired = c.execute(
        "SELECT id FROM action WHERE owner='demo6' AND shop='mall' AND state='WAITING_APPROVAL' AND expires<now() LIMIT 1"
    ).fetchone()
if expired:
    r = page(
        scope("demo6", "mall"), kind="tasks", keyword=str(expired["id"]), status="done"
    )
    assert r["items"][0]["state"] == "EXPIRED"
    assert (
        page(
            scope("demo6", "mall"),
            kind="tasks",
            keyword=str(expired["id"]),
            status="todo",
        )["total"]
        == 0
    )
    report["expired_waiting_state_filtered"] = True

with dsh() as use:
    p = use("search_after_sales_records", kind="applications", limit=2)
    assert p["ok"]
    q = use(
        "search_after_sales_records",
        kind="applications",
        limit=2,
        cursor=p["data"]["next_cursor"],
    )
    assert q["ok"] and not (
        {r["application_ref"] for r in p["data"]["items"]}
        & {r["application_ref"] for r in q["data"]["items"]}
    )
report.update(
    status="passed",
    dsh={
        "mode": "actual runProfile, scripted read-only calls; no autonomous model",
        "tools": len(TRACE[0]["tools"]),
        "calls": 2,
        "trace": TRACE,
    },
)
out = ROOT / "artifacts/after-sales-pages"
out.mkdir(parents=True, exist_ok=True)
(out / "result.json").write_text(
    json.dumps(report, ensure_ascii=False, default=str, indent=2)
)
(out / "browser-targets.json").write_text(
    json.dumps(
        {
            key: {"first": rows[0], "last": rows[-1]}
            for key, rows in all_rows.items()
            if rows
        },
        ensure_ascii=False,
        default=str,
        indent=2,
    )
)
print(json.dumps({k: v for k, v in report.items() if k != "dsh"}, ensure_ascii=False))
