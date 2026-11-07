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
                "SELECT ticket,code,receipt,article,stage,total FROM claim JOIN line USING(code) WHERE client=? AND (? IS NULL OR receipt=?)",
                (user, receipt, receipt),
            )
        ]


@app.get("/claims/{ticket}")
def claim(ticket: int, user=Depends(customer)):
    with store() as c:
        return one(
            c,
            "SELECT ticket,code,receipt,article,stage,total FROM claim JOIN line USING(code) WHERE ticket=? AND client=?",
            ticket,
            user,
        )
