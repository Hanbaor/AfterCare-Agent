"""Live Agent/MCP/mall development evaluation. Never substitute replay for model calls."""

import asyncio, hashlib, json, subprocess, sys, time
from uuid import uuid4
from aftercare import agent
from aftercare.db import db, emit, scope
from aftercare.config import ROOT

sys.path.insert(0, str(ROOT / "tests"))
from test_shopping import guest


async def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--version", choices=["v1", "v2"], default="v2")
    parser.add_argument("--output", default="live-v2")
    opts = parser.parse_args()
    if not __import__("re").fullmatch(r"[a-zA-Z0-9_-]+", opts.output):
        parser.error("invalid output directory")
    dataset = ROOT / ("data/evals/conversation-repair-" + opts.version + ".json")
    cases = json.loads(dataset.read_text())["cases"]
    out = ROOT / "artifacts/conversation-repair" / opts.output
    out.mkdir(parents=True, exist_ok=True)
    attempts = 0
    original = agent.completion

    async def limited(*args, **kwargs):
        nonlocal attempts
        if attempts >= 36:
            raise RuntimeError("This evaluation reached its additional 36-attempt cap")
        attempts += 1
        return await original(*args, **kwargs)

    agent.completion = limited  # actual provider, only adds a lower per-run limit
    report = {
        "code": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "dataset_sha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
        "type": "development integration; not original 48-task benchmark; model called only when runtime routes to it",
        "cases": [],
    }
    for case in cases:
        row = {
            "id": case["id"],
            "expectation": case["expect"],
            "source": case["source"],
            "status": "running",
            "turns": [],
        }
        with guest() as c:
            owner = c.get("/api/me").json()["owner"]
            chat = uuid4()
            s = scope(owner, "mall")
            with db() as d:
                d.execute(
                    "INSERT INTO chat(id,owner,shop,title,external_driver) VALUES(%s,%s,'mall','QA public dialogue evaluation',true)",
                    (chat, owner),
                )
            for sku, qty in case["cart"]:
                c.post(
                    "/api/shopping/cart",
                    json={"sku": sku, "previous": 0, "quantity": qty},
                ).raise_for_status()
            row["chat"] = str(chat)
            try:
                for text in case["turns"]:
                    with db() as d:
                        emit(d, s, "user", {"message": text}, chat)
                    started = time.monotonic()
                    reply = await agent.run(
                        {
                            "id": uuid4(),
                            "chat": chat,
                            "owner": owner,
                            "shop": "mall",
                            "input": text,
                        }
                    )
                    row["turns"].append(
                        {
                            "user": text,
                            "assistant": reply,
                            "seconds": round(time.monotonic() - started, 3),
                        }
                    )
                    with db() as d:
                        emit(d, s, "assistant", {"message": reply}, chat)
                with db() as d:
                    tools = [
                        r["body"]
                        for r in d.execute(
                            "SELECT body FROM event WHERE chat=%s AND kind='tool' ORDER BY id",
                            (chat,),
                        ).fetchall()
                    ]
                expected = case["expect"]
                kind = expected["kind"]
                last = row["turns"][-1]["assistant"]
                if kind.startswith("catalog"):
                    name = (
                        "browse_shopping_ideas"
                        if kind == "catalog_browse"
                        else "search_products"
                    )
                    relevant = [t for t in tools if t["name"] == name]
                    assert relevant and relevant[-1]["result"]["ok"], (
                        "required catalog tool missing/failed"
                    )
                    actual = relevant[-1]
                    data = actual["result"]["data"]
                    if "keyword" in expected:
                        assert actual["arguments"]["keyword"] == expected["keyword"], (
                            "wrong product keyword"
                        )
                    if "budget" in expected:
                        assert (
                            actual["arguments"]["max_price_cents"] == expected["budget"]
                        ), "budget lost"
                    if expected.get("empty"):
                        assert data["items"] == [], (
                            "unsupported product unexpectedly found"
                        )
                    else:
                        if expected.get("keyword") not in {"裤子", "钱包"}:
                            assert data["items"], "expected grounded candidates"
                if "quantities" in expected:
                    bag = c.get("/api/shopping/cart").raise_for_status().json()
                    assert {l["sku"]: l["quantity"] for l in bag["lines"]} == expected[
                        "quantities"
                    ], "cart state differs"
                if kind == "clarification":
                    assert any(
                        v in last
                        for v in ["哪", "没有匹配", "没确定", "没有确定", "选好"]
                    ), "no useful clarification"
                if expected.get("no_writes") or kind in {
                    "no_mutation",
                    "clarification",
                }:
                    assert not any(
                        t["name"]
                        in {
                            "apply_cart_command",
                            "prepare_return_application",
                            "commit_return_application",
                            "create_service_request",
                            "create_handoff",
                        }
                        for t in tools
                    ), "unexpected write"
                for required in expected.get("required", []):
                    assert required in last, "missing capability boundary"
                for forbidden in expected.get("forbidden", []):
                    assert forbidden not in last, "unsupported completion claim"
                assert c.get("/api/shopping/orders").json()["total"] == 0, (
                    "unexpected order"
                )
                row.update(status="passed", tools=tools)
            except Exception as exc:
                row.update(
                    status="failed", error=type(exc).__name__ + ": " + str(exc)[:600]
                )
            with db() as d:
                row["usage"] = d.execute(
                    "SELECT outcome,tokens,estimated FROM usage_attempt WHERE task=%s ORDER BY id",
                    (str(chat),),
                ).fetchall()
                row["trace"] = [
                    r
                    for r in d.execute(
                        "SELECT kind,body FROM event WHERE chat=%s ORDER BY id", (chat,)
                    ).fetchall()
                ]
        report["cases"].append(row)
        print(
            row["id"],
            row["status"],
            row.get("error", ""),
            "model attempts",
            len(row["usage"]),
            flush=True,
        )
        (out / "result.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2, default=str)
        )
    report["counts"] = {
        status: sum(r["status"] == status for r in report["cases"])
        for status in ("passed", "failed")
    }
    report["actual_model_attempts"] = sum(len(r["usage"]) for r in report["cases"])
    report["actual_or_estimated_tokens"] = sum(
        u["tokens"] for r in report["cases"] for u in r["usage"]
    )
    report["model_cases"] = sum(bool(r["usage"]) for r in report["cases"])
    report["rubric_limit"] = (
        "Objective assertions only. Clarification/social/unsupported are handling checks, not completed merchant services or human-like quality scores."
    )
    (out / "result.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str)
    )
    print(
        json.dumps(
            {k: v for k, v in report.items() if k != "cases"}, ensure_ascii=False
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
