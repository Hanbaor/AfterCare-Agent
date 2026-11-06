"""Real merchant commit followed by discarded coordinator receipt and process restart."""

import argparse, asyncio, json, subprocess
from uuid import uuid4
import httpx
from aftercare.cart_commands import prepare
from aftercare.shopping import merchant
from aftercare.db import db, scope
from aftercare.client import call
from aftercare.config import ROOT

parser = argparse.ArgumentParser()
parser.add_argument("phase", choices=["prepare", "verify"])
args = parser.parse_args()
state = ROOT / ".runtime/cart-restart-test.json"
if args.phase == "prepare":
    with httpx.Client(base_url="http://localhost:8780", trust_env=False) as c:
        c.post(
            "/api/shopping/experience",
            headers={"Origin": "http://localhost:8780"},
            json={},
        ).raise_for_status()
        owner = c.get("/api/me").json()["owner"]
    s = scope(owner, "mall")
    op = uuid4()
    payload = {
        "mode": "set",
        "sku": "AC-SKU-18",
        "previous": 0,
        "quantity": 2,
        "version": None,
    }
    prepare(s, op, payload)
    outcome = merchant(
        "cart-commands", member=s.member, body={"operation": str(op), **payload}
    )
    assert outcome["receipt"]["state"] == "APPLIED"
    with db() as c:
        assert (
            c.execute("SELECT receipt FROM cart_command WHERE id=%s", (op,)).fetchone()[
                "receipt"
            ]
            is None
        )
    state.write_text(
        json.dumps(
            {
                "owner": owner,
                "operation": str(op),
                "original_receipt": outcome["receipt"],
            }
        )
    )
    print(
        "Actual merchant committed; coordinator receipt deliberately not persisted. Restart services before verify."
    )
else:
    v = json.loads(state.read_text())

    async def verify():
        retrieved = await call(
            v["owner"], "mall", "get_cart_command", {"command_ref": v["operation"]}
        )
        repeated = await call(
            v["owner"], "mall", "apply_cart_command", {"command_ref": v["operation"]}
        )
        assert retrieved["ok"] and repeated["ok"]
        assert (
            retrieved["data"]["receipt"]
            == repeated["data"]["receipt"]
            == v["original_receipt"]
        )
        assert repeated["data"]["cart"]["lines"][0]["quantity"] == 2
        with db() as c:
            assert (
                c.execute(
                    "SELECT receipt FROM cart_command WHERE id=%s", (v["operation"],)
                ).fetchone()["receipt"]
                == v["original_receipt"]
            )
        return {
            "status": "passed",
            "code": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            "operation": v["operation"],
            "method": "Actual Java commit; coordinator receipt discarded; restart MCP/worker/web and Java portal; query same operation then replay",
            "same_receipt": True,
            "quantity_after_replay": 2,
        }

    result = asyncio.run(verify())
    (ROOT / "artifacts/conversation-repair/restart.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2)
    )
    print(json.dumps(result))
