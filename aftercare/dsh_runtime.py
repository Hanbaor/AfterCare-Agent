"""Materialize locked DSH dependencies on the WSL Linux filesystem, preserving repository sources."""

import fcntl
import hashlib
import shutil
import subprocess
from pathlib import Path

from .config import ROOT


def runtime():
    source = ROOT / "integrations/dsh"
    fingerprint = hashlib.sha256(
        (source / "package-lock.json").read_bytes()
        + (source / "package.json").read_bytes()
    ).hexdigest()
    target = Path.home() / ".cache/aftercare/dsh" / fingerprint[:20]
    target.mkdir(parents=True, exist_ok=True)
    with (target / ".install.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (target / ".installed").exists():
            for name in ("package.json", "package-lock.json"):
                shutil.copyfile(source / name, target / name)
            # Installer output belongs on stderr; stdout is reserved for interoperability evidence.
            import sys

            subprocess.run(
                ["npm", "ci", "--no-audit", "--no-fund"],
                cwd=target,
                check=True,
                stdout=sys.stderr,
            )
            (target / ".installed").write_text(fingerprint)
        for name in ("host.mjs", "plugin.yaml"):
            shutil.copyfile(source / name, target / name)
    return target
