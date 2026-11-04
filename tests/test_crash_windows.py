import asyncio
from contextlib import contextmanager
import socket
import subprocess
import sys
import time
from uuid import UUID

import httpx
import pytest
from aftercare.client import client
from aftercare.db import db
from aftercare.dataset import connect
from conftest import fixture_order, signed, invoke

# Faults are installed only inside a dedicated test process on a temporary loopback port.
CHILD = """
import os,sys,uvicorn
from aftercare import actions
from aftercare.commerce import Shop
mode,port=sys.argv[1:]
app='aftercare.mcp_service:app'
if mode=='prepare':
    original=actions.prepare
    def crash(*args,**kwargs):
        original(*args,**kwargs)
        os._exit(81)
    actions.prepare=crash
elif mode=='approve':
    app='aftercare.web:app'
    original=actions.decide
    def crash(*args,**kwargs):
        original(*args,**kwargs)
        os._exit(82)
    actions.decide=crash
elif mode=='send':
    def crash(*args,**kwargs):
        os._exit(83)
    Shop.submit=crash
uvicorn.run(app,host='127.0.0.1',port=int(port),access_log=False)
"""


@contextmanager
def doomed(mode):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen([sys.executable, "-c", CHILD, mode, str(port)])
    try:
        for _ in range(200):
            try:
                if (
                    httpx.get(
                        base + ("/api/me" if mode == "approve" else "/mcp"), timeout=0.5
                    ).status_code
                    == 401
                ):
                    break
            except httpx.HTTPError:
                time.sleep(0.3)
        else:
            raise RuntimeError("fault service startup timeout")
        yield base
        assert proc.wait(timeout=10) == {"prepare": 81, "approve": 82, "send": 83}[mode]
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=15)


async def disconnect(base, tool, args):
    with pytest.raises(Exception):
        async with client("demo6", "mall", url=base + "/mcp") as host:
            await host.call_tool(tool, args)


def test_crash_after_prepare_after_approval_before_send():
    order, item = fixture_order("mall")
    args = {"order_item_ref": item, "reason_code": "QUALITY", "reason": "开关失灵"}
    with signed("demo6", "mall") as owner, signed("demo2", "mall") as other:
        with doomed("prepare") as base:
            asyncio.run(disconnect(base, "prepare_return_application", args))
        with db() as c:
            rows = c.execute(
                "SELECT id,version FROM action WHERE item=%s AND shop='mall'", (item,)
            ).fetchall()
        assert len(rows) == 1
        p = invoke(owner, "prepare_return_application", **args)
        assert (
            UUID(p["action_ref"]) == rows[0]["id"]
            and p["version"] == rows[0]["version"]
        )
        ref = p["action_ref"]
        with doomed("approve") as base:
            with pytest.raises(httpx.TransportError):
                owner.post(
                    base + "/api/confirm/" + ref,
                    json={"version": p["version"], "hash": p["hash"], "approve": True},
                )
        assert owner.get("/api/confirm/" + ref).json()["state"] == "APPROVED"
        with doomed("send") as base:
            asyncio.run(
                disconnect(base, "commit_return_application", {"action_ref": ref})
            )
        assert owner.get("/api/confirm/" + ref).json()["state"] == "SUBMITTING"
        assert other.get("/api/confirm/" + ref).status_code == 404
        with connect() as c, c.cursor() as q:
            q.execute(
                "SELECT count(*) FROM oms_order_return_apply WHERE order_id=%s",
                (order,),
            )
            assert q.fetchone()[0] == 0
        for _ in range(90):
            result = owner.get("/api/confirm/" + ref).json()
            if result["state"] == "SUCCEEDED":
                break
            time.sleep(0.7)
        assert result["state"] == "SUCCEEDED"
        with connect() as c, c.cursor() as q:
            q.execute(
                "SELECT id FROM oms_order_return_apply WHERE order_id=%s", (order,)
            )
            assert q.fetchall() == ((int(result["application"]),),)
        print("three process exits, one plan and receipt", ref, result["application"])


def test_same_query_is_scoped_for_two_customers():
    with signed("demo1", "mall") as a, signed("demo2", "mall") as b:
        first = invoke(a, "search_orders", keyword="耳机")
        second = invoke(b, "search_orders", keyword="耳机")
        assert first and second
        with connect() as c, c.cursor() as q:
            for rows, member in [(first, 81001), (second, 81002)]:
                for r in rows:
                    q.execute(
                        "SELECT member_id FROM oms_order WHERE id=%s", (r["order_ref"],)
                    )
                    assert q.fetchone()[0] == member
        assert {r["order_ref"] for r in first}.isdisjoint(
            r["order_ref"] for r in second
        )
