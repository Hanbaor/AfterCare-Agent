import argparse
import json
import os
import platform
import subprocess
import sys

from .config import ROOT


def run(*args):
    subprocess.run(args, check=True, cwd=ROOT)


def main():
    p = argparse.ArgumentParser(prog="aftercare")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("doctor", "bootstrap", "down", "report"):
        sub.add_parser(name)
    up = sub.add_parser("up")
    up.add_argument("--backend", choices=["mall", "reference"], default="mall")
    seed = sub.add_parser("seed")
    seed.add_argument("--scenario", choices=["demo"], default="demo")
    seed.add_argument("--verify", action="store_true")
    verify = sub.add_parser("verify")
    verify.add_argument("--suite", choices=["critical"], default="critical")
    ev = sub.add_parser("eval")
    ev.add_argument("--split", choices=["dev", "holdout"], required=True)
    ev.add_argument("--variant", choices=["full", "baseline"], required=True)
    ev.add_argument("--repeat", type=int, choices=[1, 2], default=2)
    args = p.parse_args()
    if "microsoft" not in platform.release().lower() or not os.getenv(
        "WSL_DISTRO_NAME"
    ):
        p.error("必须在本机 WSL2 中运行")
    if args.cmd == "bootstrap":
        run("bash", "scripts/bootstrap.sh")
    elif args.cmd == "up":
        compose = ["docker", "compose"]
        if args.backend == "mall":
            compose += ["--profile", "mall"]
        run(*compose, "up", "-d", "--wait")
        run("uv", "run", "--locked", "alembic", "upgrade", "head")
        run("bash", "scripts/services.sh", "start")
    elif args.cmd == "down":
        run("bash", "scripts/services.sh", "stop")
        run("docker", "compose", "--profile", "mall", "stop")
    elif args.cmd == "seed":
        from .dataset import seed_mall
        from .reference import seed
        from .db import seed_accounts
        from .policy import ingest

        seed_accounts()
        seed()
        print("indexed", ingest())
        print(json.dumps(seed_mall(), indent=2))
    elif args.cmd == "eval":
        import asyncio

        sys.path.insert(0, str(ROOT))
        from evals.runner import campaign

        try:
            asyncio.run(campaign(args.split, args.variant, args.repeat))
        except RuntimeError as exc:
            sys.exit(str(exc))
    elif args.cmd == "verify":
        run("uv", "run", "--locked", "pytest", "-q", "tests")
    elif args.cmd == "doctor":
        from importlib.metadata import version
        import shutil
        import httpx

        print(os.environ["WSL_DISTRO_NAME"], platform.release(), ROOT, sys.version)
        ok = True
        for exe in ("uv", "git", "node", "npm", "docker"):
            path = shutil.which(exe)
            valid = path and not path.startswith("/mnt/")
            print(
                exe,
                path,
                subprocess.getoutput(exe + " --version")
                if valid
                else "missing Linux tool",
            )
            ok = ok and valid
        for pkg in ("mcp", "langgraph", "fastapi", "psycopg"):
            print(pkg, version(pkg))
        for url in ("http://127.0.0.1:8780/", "http://127.0.0.1:18782/health"):
            try:
                r = httpx.get(url, timeout=5)
                r.raise_for_status()
                print(url, r.status_code)
            except httpx.HTTPError:
                print(url, "不可达")
                ok = False
        configured = all(
            os.getenv(k) for k in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
        )
        print("model_configured", configured)
        if not ok or not configured:
            sys.exit(1)
    elif args.cmd == "report":
        path = ROOT / "docs/ACCEPTANCE.md"
        if not path.is_file():
            sys.exit("验收报告尚未生成")
        print(path.read_text())
