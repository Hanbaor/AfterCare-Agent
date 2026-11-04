from collections import Counter, defaultdict
import json
from aftercare.config import ROOT


def generate():
    reports = []
    files = {p.name: p for p in (ROOT / "artifacts/evals").glob("*/eval-*.json")}
    files.update({p.name: p for p in (ROOT / ".runtime").glob("eval-*.json")})
    for path in sorted(files.values()):
        raw = json.loads(path.read_text())
        rows = raw["results"]
        by_category = defaultdict(Counter)
        for r in rows:
            by_category[r["category"]][r["status"]] += 1
        successful = sum(r["status"] == "passed" for r in rows)
        expected = (
            len(
                json.loads(
                    (ROOT / "evals" / (raw["manifest"]["split"] + ".json")).read_text()
                )
            )
            * raw["manifest"]["repeat"]
        )
        reports.append(
            {
                "manifest": raw["manifest"],
                "series": "首次运行（环境故障）"
                if (ROOT / "artifacts/evals/first-attempt" / path.name).is_file()
                else "配对评测",
                "correct": successful,
                "planned": expected,
                "observed": len(rows),
                "by_category": by_category,
                "by_repeat": {
                    i: dict(Counter(r["status"] for r in rows if r["iteration"] == i))
                    for i in range(raw["manifest"]["repeat"])
                },
                "application_completion": [
                    sum(
                        r.get("new_returns") == 1 and r["status"] == "passed"
                        for r in rows
                        if r.get("expected_returns") == 1
                    ),
                    sum(r.get("expected_returns") == 1 for r in rows),
                ],
                "handoffs": sum(r.get("handoffs", 0) for r in rows),
                "attempts": sum(r.get("attempts", 0) for r in rows),
                "tokens_including_estimates": sum(r.get("tokens", 0) for r in rows),
                "failed": [r for r in rows if r["status"] != "passed"],
                "raw": path.name,
            }
        )
    if reports:
        (ROOT / "artifacts/eval-results.json").write_text(
            json.dumps(reports, indent=2, ensure_ascii=False) + "\n"
        )
    return reports
