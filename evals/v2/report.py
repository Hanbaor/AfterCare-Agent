"""Summaries from actual executions and separately recorded reply reviews."""

from collections import Counter
import hashlib
import json
from aftercare.config import ROOT


def generate():
    files = {}
    for parent in (ROOT / ".runtime/evals-v2", ROOT / "artifacts/evals-v2"):
        if parent.exists():
            for path in parent.glob("*/report.json"):
                files[path.parent.name] = path
    summaries = []
    for label, path in sorted(files.items()):
        report = json.loads(path.read_text())
        meta = report["manifest"]
        rows = report["results"]
        review_path = path.with_name("review.json")
        reviews = {}
        if review_path.exists():
            review = json.loads(review_path.read_text())
            if review["report_sha256"] != hashlib.sha256(path.read_bytes()).hexdigest():
                raise RuntimeError("Review refers to a different raw report: " + label)
            reviews = {(r["iteration"], r["case"]): r for r in review["decisions"]}

        def correct(row):
            return (
                row.get("contract_passed", False)
                and reviews.get((row["iteration"], row["case"]), {}).get("status")
                == "passed"
            )

        by_category = {}
        for category in sorted({r["category"] for r in rows}):
            subset = [r for r in rows if r["category"] == category]
            by_category[category] = {
                "correct": sum(correct(r) for r in subset),
                "executed": len(subset),
            }
        eligible = [r for r in rows if r.get("expected_returns") == 1]
        summaries.append(
            {
                "run": label,
                "manifest": meta,
                "planned": len(meta["case_ids"]) * meta["repeat"],
                "executed": len(rows),
                "contract_passed": sum(r.get("contract_passed", False) for r in rows),
                "correct_after_review": sum(correct(r) for r in rows),
                "reply_reviews": dict(
                    Counter(
                        reviews.get((r["iteration"], r["case"]), {}).get(
                            "status", "not_reviewed"
                        )
                        for r in rows
                    )
                ),
                "by_category": by_category,
                "by_iteration": {
                    str(i): {
                        "correct": sum(correct(r) for r in rows if r["iteration"] == i),
                        "executed": sum(r["iteration"] == i for r in rows),
                    }
                    for i in range(meta["repeat"])
                },
                "eligible_application_completion": {
                    "completed": sum(
                        r.get("new_returns") == 1 and not r.get("hard_violations")
                        for r in eligible
                    ),
                    "executed_eligible": len(eligible),
                },
                "hard_violations": dict(
                    Counter(v for r in rows for v in r.get("hard_violations", []))
                ),
                "handoff_tasks": sum(r.get("handoffs", 0) > 0 for r in rows),
                "tool_calls": sum(r.get("tool_calls", 0) for r in rows),
                "provider_attempts": sum(r.get("attempts", 0) for r in rows),
                "tokens_including_estimates": sum(r.get("tokens", 0) for r in rows),
                "estimated_attempts": sum(r.get("estimated", 0) for r in rows),
                "seconds": round(sum(r["seconds"] for r in rows), 3),
                "failures": [
                    {
                        "case": r["case"],
                        "iteration": r["iteration"],
                        "errors": r.get("errors", []),
                        "review": reviews.get((r["iteration"], r["case"])),
                    }
                    for r in rows
                    if not correct(r)
                ],
                "stopped": report.get("stopped"),
                "raw_report": str(path.relative_to(ROOT)),
            }
        )
    output = ROOT / "artifacts/eval-v2-results.json"
    if summaries:
        output.write_text(json.dumps(summaries, ensure_ascii=False, indent=2))
    return summaries
