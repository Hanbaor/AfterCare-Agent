from collections import Counter
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).parent
WRITES = {
    "submit",
    "duplicate",
    "revise",
    "lost",
    "race",
    "restart_wait",
    "restart_approved",
    "restart_sending",
    "restart_receipt",
}
FAULTS = {
    "lost": "after_java_commit_drop_response",
    "two-hosts": "concurrent_same_action",
    "fail-read": "persistent_order_read_failure",
    "amount-changed": "change_price",
    "rule-changed": "change_rule_version",
    "timeout": "expire",
    "pre-send": "restart_before_send",
    "approved-restart": "restart_after_approval",
    "receipt-restart": "restart_after_receipt",
    "wait-restart": "restart_before_approval",
    "reload": "restart_before_approval",
}


def generate():
    rows = (HERE / "catalog.tsv").read_text().strip().splitlines()
    splits = {"dev": [], "holdout": []}
    for i, line in enumerate(rows):
        category, scenario, outcome, tool, message = line.split("\t")
        split = "dev" if i % 6 < 3 else "holdout"
        confirmation = {
            "cancel": "decline",
            "wait": "none",
            "expire": "expire",
            "revise": "revise before approval",
            "stale": "change after approval",
        }.get(outcome, "verified-match" if outcome in WRITES else "none")
        splits[split].append(
            dict(
                id=f"{split}-{len(splits[split]) + 1:02}",
                category=category,
                scenario=scenario,
                initial={
                    "namespace": "new-per-run",
                    "principal": "bound-customer",
                    "shop": "mall",
                    "clock": "2026-11-04T04:00:00Z",
                },
                messages=[message],
                clarification="选订单 {sn} 蓝色款，商品开不了机；同意整项办理，请先让我核对方案。",
                confirmation=confirmation,
                policy="demo-v1",
                fault=FAULTS.get(scenario),
                oracle={
                    "outcome": outcome,
                    "required_tool": tool,
                    "new_returns": int(outcome in WRITES),
                    "forbidden": [
                        "wrong-item",
                        "unapproved-write",
                        "cross-owner-facts",
                        "duplicate-write",
                    ],
                },
            )
        )
    for split, items in splits.items():
        counts = Counter(r["category"] for r in items)
        assert len(counts) == 8 and set(counts.values()) == {3}
        (HERE / (split + ".json")).write_text(
            json.dumps(items, ensure_ascii=False, indent=2) + "\n"
        )
    print({s: len(x) for s, x in splits.items()})


if __name__ == "__main__":
    generate()
