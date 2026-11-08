"""Attach explicit post-run reply review; raw execution evidence is immutable."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("decisions", type=Path)
    parser.add_argument("--reviewer", required=True)
    args = parser.parse_args()
    raw = json.loads(args.report.read_text())
    if not raw.get("finished_at"):
        raise SystemExit("Finish or explicitly close the run before reviewing replies")
    entries = json.loads(args.decisions.read_text())
    keys = {(r["iteration"], r["case"]) for r in raw["results"]}
    seen = set()
    for row in entries:
        key = (row["iteration"], row["case"])
        if key not in keys or key in seen:
            raise SystemExit("Unknown or duplicate execution in review")
        if (
            row["status"] not in {"passed", "failed", "uncertain"}
            or not row.get("reason", "").strip()
        ):
            raise SystemExit("Every review needs a status and reason")
        seen.add(key)
    target = args.report.with_name("review.json")
    if target.exists():
        raise SystemExit(
            "Review already exists; preserve it and add a separately versioned adjudication"
        )
    target.write_text(
        json.dumps(
            {
                "report_sha256": hashlib.sha256(args.report.read_bytes()).hexdigest(),
                "reviewer": args.reviewer,
                "reviewed_at": datetime.now(timezone.utc).isoformat(),
                "rubric": "evals/v2/REVIEW.md",
                "decisions": entries,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    print(target)


if __name__ == "__main__":
    main()
