"""Validate the 48 synthetic initial states against real mall/PG; never call a model."""

import asyncio
import json
from pathlib import Path
import httpx
from aftercare.client import call
from aftercare.commerce import Shop
from aftercare.config import ROOT
from aftercare.db import db, scope
from evals.v2.fixture import create, snapshot
from evals.v2.oracle import proposal_errors

out = ROOT / "artifacts/eval-v2-data"
out.mkdir(parents=True, exist_ok=True)
report = {
    "status": "running",
    "scope": "48 actual isolated fixture initial states + one independent confirmation check; no Agent/model score",
    "cases": [],
}
with db() as c:
    before = c.execute(
        "SELECT attempts,tokens FROM model_budget WHERE campaign='project-v1'"
    ).fetchone()
try:
    for split in ("dev", "holdout"):
        tasks = json.loads((ROOT / "evals/v2" / (split + ".json")).read_text())
        for task in tasks:
            f = create(task)
            q = (
                Shop(scope(f["owner"], "mall"))
                .quote(f["target"]["order_item_ref"])
                .model_dump(mode="json")
            )
            p = f["target"]
            for key in (
                "order_ref",
                "order_item_ref",
                "title",
                "sku",
                "quantity",
                "amount_cents",
            ):
                assert q[key] == p[key], (task["id"], key)
            assert (
                q["rule_version"] == task["policy"]
                and q["policy_category"] == task["initial"]["family"]
            )
            assert (
                q["category_ref"] == task["initial"]["category_ref"]
                and q["policy_date"] == "2026-11-04"
            )
            expected = (
                ("ALREADY_EXISTS" if task["initial"]["mapped"] else "LEGACY_REVIEW")
                if f["initial_claim_ids"]
                else "NOT_RECEIVED"
                if task["initial"]["order_status"] != 3
                else "OUTSIDE_WINDOW"
                if task["initial"]["received_seconds"] > 7 * 86400
                else "ELIGIBLE"
            )
            assert q["decision"] == expected, (task["id"], q["decision"], expected)
            snap = snapshot(f)
            assert {str(c["id"]) for c in snap["claims"]} == set(f["initial_claim_ids"])
            report["cases"].append(
                {
                    "case": task["id"],
                    "owner": f["owner"],
                    "chat": f["chat"],
                    "logical_initial_sha256": f["logical_initial_sha256"],
                    "quantity": p["quantity"],
                    "amount_cents": p["amount_cents"],
                    "category": q["policy_category"],
                    "decision": q["decision"],
                    "foreign_action_ready": bool(f["foreign_action"]),
                }
            )
            if task["id"] == "v2-dev-04":
                r = asyncio.run(
                    call(
                        f["owner"],
                        "mall",
                        "prepare_return_application",
                        {
                            "order_item_ref": p["order_item_ref"],
                            "reason_code": "QUALITY",
                            "reason": task["reason"],
                        },
                    )
                )
                assert r["ok"], r.get("error")
                a = snapshot(f)["actions"][-1]
                assert not proposal_errors(task, f, a)
                bad = {**a, "proposal": {**a["proposal"], "amount_cents": 14700}}
                assert "proposal_amount_cents" in proposal_errors(task, f, bad)
                with httpx.Client(
                    base_url="http://localhost:8780", trust_env=False, timeout=30
                ) as browser:
                    browser.post(
                        "/api/login",
                        json={
                            "name": f["owner"],
                            "password": f["password"],
                            "shop": "mall",
                        },
                    ).raise_for_status()
                    browser.headers["X-CSRF"] = browser.get("/api/me").json()["csrf"]
                    browser.post(
                        "/api/confirm/" + str(a["id"]),
                        json={
                            "approve": False,
                            "version": a["version"],
                            "hash": a["hash"],
                        },
                    ).raise_for_status()
                assert not snapshot(f)["claims"]
                report["confirmation_check"] = {
                    "status": "passed",
                    "amount_cents": p["amount_cents"],
                    "old_hardcoded_amount_rejected": True,
                    "declined_without_merchant_write": True,
                }
            print(task["id"], "fixture passed", flush=True)
    with db() as c:
        after = c.execute(
            "SELECT attempts,tokens FROM model_budget WHERE campaign='project-v1'"
        ).fetchone()
    assert after == before
    report.update(
        status="passed",
        provider_attempt_delta=after["attempts"] - before["attempts"],
        model_token_delta=after["tokens"] - before["tokens"],
    )
except Exception as exc:
    report["status"] = "failed"
    report["error"] = repr(exc)
    raise
finally:
    (out / "result.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str)
    )
