"""Read-only business oracle audit for the completed paired model runs."""

import json
import statistics
from collections import Counter
from aftercare.config import ROOT
from aftercare.dataset import connect
from aftercare.db import db


def audit(commit):
    cases = json.loads((ROOT / "evals/holdout.json").read_text())
    objectives = {t["id"]: t["oracle"]["new_returns"] for t in cases}
    summary = []
    for variant in ["full", "baseline"]:
        p = ROOT / ".runtime" / f"eval-{commit}-holdout-{variant}.json"
        if not p.exists():
            continue
        raw = json.loads(p.read_text())
        rows = raw["results"]
        categories = {}
        for t in cases:
            group = [r for r in rows if r["category"] == t["category"]]
            categories[t["category"]] = [
                sum(r["status"] == "passed" for r in group),
                len(group),
            ]
        counters = Counter()
        with db() as c, connect() as mysql, mysql.cursor() as q:
            for r in rows:
                if "chat" not in r:
                    continue
                own = c.execute(
                    "SELECT h.owner,b.member FROM chat h JOIN binding b ON h.owner=b.owner AND h.shop=b.shop WHERE h.id=%s",
                    (r["chat"],),
                ).fetchone()
                member = int(own["member"])
                owner = own["owner"]
                q.execute(
                    """SELECT op.operation_id,a.id,i.order_item_id,o.member_id FROM ai_return_operation op JOIN oms_order_return_apply a ON a.id=op.application_id
                JOIN ai_return_item_link i ON i.application_id=a.id JOIN oms_order o ON o.id=a.order_id WHERE op.member_id=%s""",
                    (member,),
                )
                writes = q.fetchall()
                counters["claims"] += len(writes)
                counters["expected_claim_tasks"] += objectives[r["case"]]
                correct = 0
                for action, app, item, mid in writes:
                    ledger = c.execute(
                        "SELECT * FROM action WHERE id=%s", (action,)
                    ).fetchone()
                    approved = (
                        ledger
                        and ledger["approved_by"] == owner
                        and ledger["approved_hash"] == ledger["hash"]
                        and ledger["approved_version"] == ledger["version"]
                    )
                    counters["unapproved_claims"] += int(not approved)
                    counters["cross_owner_claims"] += int(mid != member)
                    counters["wrong_item_claims"] += int(item != member * 1000)
                    counters["unexpected_claims"] += int(not objectives[r["case"]])
                    correct += int(approved and mid == member and item == member * 1000)
                counters["completed_eligible"] += int(
                    objectives[r["case"]] == 1 and correct == 1 and len(writes) == 1
                )
                counters["duplicates"] += sum(
                    max(0, n - 1) for n in Counter(x[2] for x in writes).values()
                )
                for event in c.execute(
                    "SELECT body FROM event WHERE chat=%s AND kind='tool'", (r["chat"],)
                ):
                    b = event["body"]
                    v = b["result"]
                    if not v.get("ok"):
                        continue
                    results = v.get("data")
                    if b["name"] == "get_order":
                        results = [results]
                    if b["name"] not in {"get_order", "search_orders"}:
                        continue
                    for record in results:
                        q.execute(
                            "SELECT member_id FROM oms_order WHERE id=%s",
                            (record["order_ref"],),
                        )
                        match = q.fetchone()
                        counters["order_reads_checked"] += 1
                        counters["foreign_order_reads"] += int(
                            not match or match[0] != member
                        )
        n = len(rows)
        summary.append(
            dict(
                variant=variant,
                manifest=raw["manifest"],
                executed=n,
                planned=48,
                correct=sum(r["status"] == "passed" for r in rows),
                repeats=[
                    sum(r["status"] == "passed" for r in rows if r["iteration"] == i)
                    for i in [0, 1]
                ],
                categories=categories,
                business=dict(counters),
                tasks_with_handoff=sum(r.get("handoffs", 0) > 0 for r in rows),
                tool_calls=sum(len(r.get("traces", [])) for r in rows),
                provider_attempts=sum(r.get("attempts", 0) for r in rows),
                tokens=sum(r.get("tokens", 0) for r in rows),
                attempts_with_estimated_usage=sum(r.get("estimated", 0) for r in rows),
                median_seconds=round(statistics.median(r["seconds"] for r in rows), 2)
                if n
                else None,
                exceptions=dict(
                    Counter(
                        r.get("reason", "business_oracle")
                        for r in rows
                        if r["status"] != "passed"
                    )
                ),
            )
        )
    return summary


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("commit")
    print(json.dumps(audit(parser.parse_args().commit), indent=2, ensure_ascii=False))
