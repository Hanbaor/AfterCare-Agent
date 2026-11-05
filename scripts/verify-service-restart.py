"""Compare customer-visible service and application records across a deliberate service restart."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from conftest import signed

ui = json.loads((ROOT / "artifacts/service-ui/result.json").read_text())
live = json.loads((ROOT / "artifacts/service-live/report.json").read_text())
case = next(r for r in live["cases"] if r["name"] == "return_and_status_challenge")


def snapshot():
    with signed("demo6", "mall") as c:
        ticket = c.get("/api/tickets/" + ui["ticket"])
        ticket.raise_for_status()
        action = c.get("/api/confirm/" + case["action"])
        action.raise_for_status()
        return {"ticket": ticket.json(), "action": action.json()}


before = snapshot()
subprocess.run(["bash", "scripts/services.sh", "stop"], cwd=ROOT, check=True)
subprocess.run(["bash", "scripts/services.sh", "start"], cwd=ROOT, check=True)
after = snapshot()
assert before == after, "customer-visible records changed across restart"
assert after["action"]["state"] == "SUCCEEDED"
result = {
    "status": "passed",
    "code_commit": subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip(),
    "ticket": ui["ticket"],
    "message_count": len(after["ticket"]["messages"]),
    "application": after["action"]["application"],
    "snapshot_sha256": hashlib.sha256(
        json.dumps(after, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest(),
}
(ROOT / "artifacts/service-restart.json").write_text(
    json.dumps(result, ensure_ascii=False, indent=2)
)
print(
    "passed: customer case messages and registered application survived service restart"
)
