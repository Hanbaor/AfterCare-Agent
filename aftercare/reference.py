"""Independent shop. SQLite is owned exclusively by this process."""

import os
import hashlib
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, Header, HTTPException, Query

from .config import ROOT, required
from .dataset import rows

MERCHANT_RULE = json.loads((ROOT / "data/policies/rules.json").read_text())["reference"]
SCENARIO = json.loads((ROOT / "data/scenarios/demo.json").read_text())
app = FastAPI(title="参考商店")
PATH = ROOT / ".runtime/reference.sqlite"


@contextmanager
def store():
    c = sqlite3.connect(PATH, timeout=10)
    c.row_factory = sqlite3.Row
    try:
        with c:
            yield c
    finally:
        c.close()


def seed():
    with store() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS purchase(receipt TEXT PRIMARY KEY,client TEXT,placed TEXT,phase TEXT);
        CREATE TABLE IF NOT EXISTS line(code TEXT PRIMARY KEY,receipt TEXT,article TEXT,variant TEXT,units INTEGER,unit_cost INTEGER);
        CREATE TABLE IF NOT EXISTS line_taxonomy(code TEXT PRIMARY KEY, assortment TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS claim(ticket INTEGER PRIMARY KEY,client TEXT,code TEXT UNIQUE,operation TEXT,fingerprint TEXT,stage TEXT,explanation TEXT,total INTEGER, UNIQUE(client,operation));
        CREATE INDEX IF NOT EXISTS claim_customer_window ON claim(client,ticket DESC);
        """)
        for o in rows():
            receipt = "BUY-" + str(o["id"])
            c.execute(
                "INSERT OR IGNORE INTO purchase VALUES(?,?,?,?)",
                (
                    receipt,
                    f"client-{o['member'] - 81000}",
                    o["date"],
                    "received" if o["status"] == 3 else "pending",
                ),
            )
            for i in o["items"]:
                c.execute(
                    "INSERT OR IGNORE INTO line VALUES(?,?,?,?,?,?)",
                    (
                        f"L-{i['id']}",
                        receipt,
                        i["title"],
                        f"V{i['sku']}",
                        i["quantity"],
                        i["cents"],
                    ),
                )
                groups = [
                    "devices",
                    "portable",
                    "devices",
                    "living",
                    "portable",
                    "devices",
                    "devices",
                    "portable",
                    "portable",
                    "devices",
                    "living",
                    "living",
                ]
                c.execute(
                    "INSERT OR IGNORE INTO line_taxonomy VALUES(?,?)",
                    (f"L-{i['id']}", groups[i["sku"] // 2]),
                )


def customer(x_reference_key: str = Header(), x_customer: str = Header()):
    if not secrets.compare_digest(x_reference_key, required("REFERENCE_SECRET")):
        raise HTTPException(401)
    return x_customer


def writes_enabled():
    return os.getenv("REFERENCE_RETURNS_ENABLED", "true").lower() == "true"


@app.get("/features")
def features(user=Depends(customer)):
    return {"can_claim": writes_enabled(), "line_mode": "entire", "can_track": True}


def one(c, sql, *args):
    row = c.execute(sql, args).fetchone()
    if row is None:
        raise HTTPException(404)
    return dict(row)


@app.get("/purchases")
def purchases(
    q: str = "",
    p: int = Query(1, ge=1, le=1000),
    since: str = "1900",
    until: str = "2200",
    user=Depends(customer),
):
    with store() as c:
        return [
            dict(r)
            for r in c.execute(
                "SELECT DISTINCT p.* FROM purchase p JOIN line l USING(receipt) WHERE client=? AND placed BETWEEN ? AND ? AND (article LIKE ? OR receipt LIKE ?) ORDER BY placed DESC,receipt LIMIT 10 OFFSET ?",
                (
                    user,
                    since.replace("T", " "),
                    until.replace("T", " "),
                    f"%{q}%",
                    f"%{q}%",
                    (p - 1) * 10,
                ),
            )
        ]


@app.get("/purchases/{receipt}")
def purchase(receipt: str, user=Depends(customer)):
    with store() as c:
        r = one(c, "SELECT * FROM purchase WHERE receipt=? AND client=?", receipt, user)
        r["lines"] = [
            dict(l)
            for l in c.execute(
                "SELECT * FROM line WHERE receipt=? ORDER BY code", (receipt,)
            )
        ]
        return r


def assess(c, user, code):
    r = one(
        c,
        "SELECT l.*,placed,phase FROM line l JOIN purchase USING(receipt) WHERE client=? AND code=?",
        user,
        code,
    )
    days = (
        datetime.fromisoformat(SCENARIO["clock"]).replace(tzinfo=None)
        - datetime.fromisoformat(r["placed"])
    ).days
    status = (
        "ELIGIBLE"
        if r["phase"] == "received" and 0 <= days <= MERCHANT_RULE["days"]
        else "INELIGIBLE"
    )
    if c.execute("SELECT 1 FROM claim WHERE code=?", (code,)).fetchone():
        status = "ALREADY_EXISTS"
    group = c.execute(
        "SELECT assortment FROM line_taxonomy WHERE code=?", (code,)
    ).fetchone()
    policy_date = (
        datetime.fromisoformat(SCENARIO["clock"])
        .astimezone(ZoneInfo("Asia/Shanghai"))
        .date()
        .isoformat()
    )
    return dict(
        **r,
        decision=status,
        tariff=MERCHANT_RULE["version"],
        assortment=group["assortment"] if group else None,
        calendar_date=policy_date,
        days_allowed=MERCHANT_RULE["days"],
    )


@app.get("/lines/{code}/assessment")
def assessment(code: str, user=Depends(customer)):
    if not writes_enabled():
        return {"error": "UNSUPPORTED_CAPABILITY"}
    with store() as c:
        return assess(c, user, code)


@app.post("/claims")
def submit(payload: dict, user=Depends(customer)):
    with store() as c:
        c.execute("BEGIN IMMEDIATE")
        fingerprint = hashlib.sha256(
            json.dumps(payload, sort_keys=True).encode()
        ).hexdigest()
        prev = c.execute(
            "SELECT * FROM claim WHERE client=? AND operation=?",
            (user, payload["request"]),
        ).fetchone()
        if prev:
            return (
                {"ticket": prev["ticket"]}
                if prev["fingerprint"] == fingerprint
                else {"error": "PAYLOAD_CONFLICT"}
            )
        if not writes_enabled():
            return {"error": "UNSUPPORTED_CAPABILITY"}
        r = assess(c, user, payload["code"])
        if datetime.fromisoformat(payload["until"]) <= datetime.now(timezone.utc):
            return {"error": "APPROVAL_EXPIRED"}
        if r["decision"] != "ELIGIBLE":
            return {"error": r["decision"]}
        expected = [
            r["units"],
            r["unit_cost"] * r["units"],
            r["tariff"],
            r["article"],
            r["variant"],
            r["assortment"],
            r["calendar_date"],
        ]
        if payload["accepted"] != expected:
            return {"error": "PROPOSAL_STALE"}
        ticket = c.execute(
            "INSERT INTO claim(client,code,operation,fingerprint,stage,explanation,total) VALUES(?,?,?,?,'queued',?,?)",
            (
                user,
                payload["code"],
                payload["request"],
                fingerprint,
                payload["why"],
                expected[1],
            ),
        ).lastrowid
        return {"ticket": ticket}


@app.get("/requests/{op}")
def request(op: str, user=Depends(customer)):
    with store() as c:
        return one(
            c, "SELECT ticket FROM claim WHERE operation=? AND client=?", op, user
        )


@app.get("/claims")
def claims(receipt: str | None = None, user=Depends(customer)):
    with store() as c:
        return [
            dict(x)
            for x in c.execute(
                "SELECT ticket,code,receipt,article,variant,units,stage,total FROM claim JOIN line USING(code) WHERE client=? AND (? IS NULL OR receipt=?)",
                (user, receipt, receipt),
            )
        ]


@app.get("/claim-window")
def claim_window(
    phrase: str = Query(default="", max_length=80),
    stage_group: str = "all",
    take: int = Query(default=20, ge=1, le=50),
    before_ticket: int | None = Query(default=None, ge=1, le=9223372036854775807),
    receipt: str | None = None,
    user=Depends(customer),
):
    if stage_group not in {"all", "todo", "progress", "done"}:
        raise HTTPException(422, "invalid stage group")
    tail = " FROM claim c JOIN line l ON l.code=c.code JOIN purchase p ON p.receipt=l.receipt WHERE c.client=? AND p.client=?"
    args = [user, user]
    if receipt:
        tail += " AND l.receipt=?"
        args.append(receipt)
    if phrase.strip():
        like = (
            "%"
            + phrase.strip().replace("=", "==").replace("%", "=%").replace("_", "=_")
            + "%"
        )
        tail += " AND (l.article LIKE ? ESCAPE '=' OR l.receipt LIKE ? ESCAPE '=' OR CAST(c.ticket AS TEXT) LIKE ? ESCAPE '=')"
        args += [like, like, like]
    with store() as c:
        c.execute("BEGIN")
        counts = {"all": 0, "todo": 0, "progress": 0, "done": 0}
        for row in c.execute(
            "SELECT c.stage,COUNT(*) n" + tail + " GROUP BY c.stage", args
        ):
            group = "done" if row["stage"] in {"settled", "denied"} else "progress"
            counts[group] += row["n"]
            counts["all"] += row["n"]
        if stage_group == "todo":
            tail += " AND 0=1"
        elif stage_group == "done":
            tail += " AND c.stage IN ('settled','denied')"
        elif stage_group == "progress":
            tail += " AND (c.stage IS NULL OR c.stage NOT IN ('settled','denied'))"
        if before_ticket:
            tail += " AND c.ticket<?"
            args.append(before_ticket)
        records = [
            dict(r)
            for r in c.execute(
                "SELECT c.ticket,c.code,l.receipt,l.article,l.variant,l.units,c.stage,c.total"
                + tail
                + " ORDER BY c.ticket DESC LIMIT ?",
                [*args, take + 1],
            )
        ]
    return {
        "records": records[:take],
        "tallies": counts,
        "total": counts[stage_group],
        "older_than": str(records[take - 1]["ticket"]) if len(records) > take else None,
    }


@app.get("/claims/{ticket}")
def claim(ticket: int, user=Depends(customer)):
    with store() as c:
        return one(
            c,
            "SELECT ticket,code,receipt,article,variant,units,stage,total FROM claim JOIN line USING(code) WHERE ticket=? AND client=?",
            ticket,
            user,
        )
