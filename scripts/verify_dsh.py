"""Drive DSH's official runProfile tool registry from a test user. No model calls."""

from contextlib import contextmanager
import json
import os
import shutil
import subprocess
import sys
import time
from uuid import uuid4

from aftercare.config import ROOT
from aftercare.dsh_runtime import runtime
from aftercare.dataset import connect

sys.path.insert(0, str(ROOT / "tests"))
from conftest import signed, fixture_order

TRACE = []


@contextmanager
def dsh():
    node = shutil.which("node")
    if not node or node.startswith("/mnt/"):
        raise RuntimeError("需要 Linux Node（含 WSL2）")
    with signed("demo6", "mall") as signed_in:
        issued = signed_in.post("/api/tool-token", json={})
        issued.raise_for_status()
        bearer = issued.json()["token"]
    started = time.monotonic()
    p = subprocess.Popen(
        [node, str(runtime() / "host.mjs")],
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env={
            **{
                k: os.environ[k]
                for k in ("PATH", "HOME", "LANG", "TERM")
                if k in os.environ
            },
            "MCP_TOKEN": bearer,
            "AFTERCARE_ROOT": str(ROOT),
        },
    )

    def receive():
        for line in p.stdout:
            if line.startswith("AFTERCARE "):
                return json.loads(line.partition(" ")[2])
        raise RuntimeError(f"DSH ended: {p.poll()}")

    try:
        names = receive()["names"]
        assert len(names) == 27
        assert {
            "search_products",
            "get_product",
            "cancel_return_draft",
            "create_service_request",
            "list_service_requests",
            "search_service_requests",
            "search_after_sales_records",
            "get_service_request",
        } <= {name.removeprefix("mcp__aftercare__") for name in names}
        TRACE.append(
            {
                "host_pid": p.pid,
                "tools": names,
                "startup_ms": round((time.monotonic() - started) * 1000),
            }
        )

        def invoke(name, **args):
            p.stdin.write(
                json.dumps({"tool": name, "args": args}, ensure_ascii=False) + "\n"
            )
            p.stdin.flush()
            result = receive()
            assert not result["isError"]
            data = json.loads(result["content"][0]["text"])
            TRACE.append(
                {
                    "tool": name,
                    "trace_id": data["trace_id"],
                    "ok": data["ok"],
                    "error": data.get("error"),
                }
            )
            return data

        yield invoke
    finally:
        p.stdin.close()
        try:
            p.wait(timeout=15)
        except subprocess.TimeoutExpired:
            p.terminate()
            p.wait(timeout=10)


def main():
    order, item = fixture_order("mall")
    with dsh() as use:
        catalog = use("search_products", keyword="鼠标", limit=2)
        assert catalog["ok"] and catalog["data"]["items"]
        product = use("get_product", product_id=catalog["data"]["items"][0]["id"])
        assert product["ok"] and product["data"]["variants"]
        ideas = use("browse_shopping_ideas")
        assert ideas["ok"] and ideas["data"]["items"]
        compare_ids = [p["id"] for p in catalog["data"]["items"]]
        for candidate in ideas["data"]["items"]:
            if len(compare_ids) >= 2:
                break
            if candidate["id"] not in compare_ids:
                compare_ids.append(candidate["id"])
        comparison = use("compare_products", product_ids=compare_ids)
        assert comparison["ok"] and len(comparison["data"]["items"]) == 2
        for name in ("get_cart_command", "apply_cart_command"):
            unknown = use(name, command_ref=str(uuid4()))
            assert not unknown["ok"] and unknown["error"]["code"] == "NOT_FOUND"
        before = use("get_cart")["data"]
        prepared = use(
            "prepare_cart_addition", product_id=product["data"]["id"], quantity=1
        )["data"]
        assert (
            prepared["requires_customer_selection"]
            and use("get_cart")["data"]["version"] == before["version"]
        )
        status = use("get_order_service_status", order_ref=order)["data"]
        assert status["tracking_available"] is False
        assert (
            use("search_orders", keyword="QA" + order)["data"][0]["order_ref"] == order
        )
        assert (
            use("get_order", order_ref=order)["data"]["items"][0]["order_item_ref"]
            == item
        )
        p = use(
            "prepare_return_application",
            order_item_ref=item,
            reason_code="QUALITY",
            reason="无法开机",
        )["data"]
        q = use(
            "prepare_return_application",
            order_item_ref=item,
            reason_code="QUALITY",
            reason="无法开机，已更换电池",
        )["data"]
        assert (
            use("commit_return_application", action_ref=p["action_ref"])["error"][
                "code"
            ]
            == "PROPOSAL_STALE"
        )
        assert (
            use("commit_return_application", action_ref=q["action_ref"])["error"][
                "code"
            ]
            == "APPROVAL_REQUIRED"
        )
        with signed("demo6", "mall") as browser:
            ref = q["action_ref"]
            actual = browser.get("/api/confirm/" + ref).json()
            assert (
                actual["proposal"]["amount_cents"] == 14700
                and actual["proposal"]["order_item_ref"] == item
            )
            assert actual["proposal"]["reason"] == "无法开机，已更换电池"
            r = browser.post(
                "/api/confirm/" + ref,
                json={
                    "version": actual["version"],
                    "hash": actual["hash"],
                    "approve": True,
                },
            )
            assert r.json()["state"] == "APPROVED"
        receipt = use("commit_return_application", action_ref=ref)["data"][
            "application"
        ]
        assert (
            use("get_after_sales_application", application_ref=receipt)["data"][
                "status"
            ]
            == "待商家审核"
        )
    with dsh() as use:
        t = use(
            "create_service_request",
            category="COMPLAINT",
            description="请人工核查售后处理说明",
            order_item_ref=item,
        )["data"]
        assert (
            use("get_service_request", ticket_ref=t["ticket_ref"])["data"]["status"]
            == "OPEN"
        )
        key = str(uuid4())
        supplement = use(
            "append_service_message",
            ticket_ref=t["ticket_ref"],
            message="请补充核对处理说明",
            message_key=key,
        )
        repeated = use(
            "append_service_message",
            ticket_ref=t["ticket_ref"],
            message="请补充核对处理说明",
            message_key=key,
        )
        assert (
            supplement["ok"]
            and repeated["data"]["version"] == supplement["data"]["version"]
        )
        assert use("get_action", action_ref=ref)["data"]["application"] == receipt
        assert (
            use("list_after_sales", order_ref=order)["data"]["applications"][0][
                "application_ref"
            ]
            == receipt
        )
    with connect() as c, c.cursor() as q:
        q.execute("SELECT id FROM oms_order_return_apply WHERE order_id=%s", (order,))
        assert q.fetchall() == ((int(receipt),),)
    print(
        json.dumps(
            {
                "code": subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], text=True
                ).strip(),
                "type": "DSH runProfile, scripted tool selection, authenticated HTTP approval",
                "dsh": "0.2.1-rc.5",
                "application": receipt,
                "action": ref,
                "trace": TRACE,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
