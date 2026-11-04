"""Bounded checks for this project's Linux processes and loopback listeners."""

import sys
import time
from pathlib import Path

import httpx
from aftercare.config import ROOT

ports = {
    "web": (8780, "/api/me", 401),
    "worker": (18782, "/health", 200),
    "mcp_service": (18781, "/mcp", 401),
    "reference": (18786, "/openapi.json", 200),
}


def live(name):
    path = ROOT / ".runtime" / (name + ".pid")
    if not path.exists():
        return False
    try:
        proc = Path("/proc") / str(int(path.read_text()))
        return (proc / "cwd").samefile(ROOT) and (
            "aftercare." + name + ":app"
        ).encode() in (proc / "cmdline").read_bytes().split(b"\0")
    except (FileNotFoundError, ProcessLookupError):
        return False


def ready(name):
    port, route, status = ports[name]
    try:
        return (
            live(name)
            and httpx.get(
                f"http://127.0.0.1:{port}{route}", timeout=2, trust_env=False
            ).status_code
            == status
        )
    except httpx.HTTPError:
        return False


names = sys.argv[2:] or list(ports)
if any(name not in ports for name in names):
    raise SystemExit(2)
mode = sys.argv[1]
if mode not in ("ready", "stopped"):
    raise SystemExit(2)
end = time.monotonic() + (120 if mode == "ready" else 45)
while time.monotonic() < end:
    pending = [
        name for name in names if (not ready(name) if mode == "ready" else live(name))
    ]
    if not pending:
        print(mode, ",".join(names))
        break
    time.sleep(0.35)
else:
    raise SystemExit(f"{mode} timeout: {pending}")
