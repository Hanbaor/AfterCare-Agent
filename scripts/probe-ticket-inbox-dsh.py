"""Read-only invocation through DSH's real runProfile; no model or application writes."""

import json
from aftercare.config import ROOT
from verify_dsh import dsh, TRACE

with dsh() as use:
    first = use("search_service_requests", limit=2)
    assert first["ok"] and len(first["data"]["items"]) == 2
    second = use("search_service_requests", cursor=first["data"]["next_cursor"], limit=2)
    assert second["ok"]
    assert not ({r["id"] for r in first["data"]["items"]} & {r["id"] for r in second["data"]["items"]})

report = {
    "status": "passed",
    "host": "DSH official runProfile",
    "mode": "scripted read-only tool selection; not autonomous model dialogue",
    "tools_discovered": len(TRACE[0]["tools"]),
    "calls": 2,
    "distinct_pages": True,
    "trace": TRACE,
}
(ROOT / "artifacts/service-inbox/dsh.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
print(json.dumps({k: v for k, v in report.items() if k != "trace"}, ensure_ascii=False))

