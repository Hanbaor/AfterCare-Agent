"""Apply the maintained mall patch to pinned upstream files in a fresh temporary tree."""

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from aftercare.config import ROOT

src = ROOT / ".runtime/mall-src"
patch = ROOT / "integrations/mall/bridge.patch"
paths = [
    line.split(" b/", 1)[1]
    for line in patch.read_text().splitlines()
    if line.startswith("diff --git ")
]
with tempfile.TemporaryDirectory(prefix="aftercare-return-patch-") as directory:
    temp = Path(directory)
    for file in paths:
        result = subprocess.run(
            ["git", "-C", str(src), "show", "HEAD:" + file], capture_output=True
        )
        if result.returncode == 0:
            target = temp / file
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(result.stdout)
    subprocess.run(["git", "apply", "--check", str(patch)], cwd=temp, check=True)
    subprocess.run(["git", "apply", str(patch)], cwd=temp, check=True)
    bridge = Path(
        "mall-portal/src/main/java/com/macro/mall/portal/controller/AfterCareBridge.java"
    )
    assert (temp / bridge).read_bytes() == (src / bridge).read_bytes()
    subprocess.run(
        ["git", "apply", "--reverse", "--check", str(patch)], cwd=temp, check=True
    )
    report = {
        "status": "passed",
        "scope": "fresh pinned-source patch application, not a complete environment rebuild",
        "upstream": subprocess.check_output(
            ["git", "-C", str(src), "rev-parse", "HEAD"], text=True
        ).strip(),
        "bridge_sha256": hashlib.sha256((temp / bridge).read_bytes()).hexdigest(),
    }
out = ROOT / "artifacts/after-sales-pages"
out.mkdir(parents=True, exist_ok=True)
(out / "patch-replay.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report))
