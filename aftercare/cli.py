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
    for name in ("doctor", "bootstrap", "down", "report", "preflight"):
        sub.add_parser(name)
    up = sub.add_parser("up")
    up.add_argument("--backend", choices=["mall", "reference"], default="mall")
    seed = sub.add_parser("seed")
    seed.add_argument("--scenario", choices=["demo"], default="demo")
    seed.add_argument("--verify", action="store_true")
    verify = sub.add_parser("verify")
    verify.add_argument("--suite", choices=["critical"], default="critical")
    ev = sub.add_parser("eval")
    ev.add_argument("--split", choices=["dev", "holdout", "handoff-dev"], required=True)
    ev.add_argument("--variant", choices=["full", "baseline"], required=True)
    ev.add_argument("--repeat", type=int, choices=[1, 2], default=2)
    ev.add_argument("--suite", choices=["v2", "legacy"], default="v2")
    ev.add_argument("--expect-model", default="Qwen/Qwen3.5-4B")
    ev.add_argument(
        "--only", help="Comma-separated development case IDs; not allowed for holdout"
    )
    args = p.parse_args()
    if platform.system() != "Linux":
        p.error("必须在 Linux 或 WSL2 环境中运行")
    if args.cmd == "bootstrap":
        run("bash", "scripts/bootstrap.sh")
    elif args.cmd == "up":
        (ROOT / ".runtime").mkdir(exist_ok=True)
        (ROOT / ".runtime/active-shop").write_text(args.backend)
        rule = json.loads((ROOT / "data/policies/rules.json").read_text())["mall"]
        scenario = json.loads((ROOT / "data/scenarios/demo.json").read_text())
        os.environ.update(
            AFTERCARE_RULE_VERSION=rule["version"],
            AFTERCARE_RETURN_DAYS=str(rule["days"]),
            AFTERCARE_SCENARIO_CLOCK=scenario["clock"],
        )
        if args.backend == "mall":
            import hashlib

            for module in ("portal", "admin"):
                jar = (
                    ROOT
                    / f".runtime/mall-src/mall-{module}/target/mall-{module}-1.0-SNAPSHOT.jar"
                )
                os.environ[f"AFTERCARE_{module.upper()}_JAR_SHA"] = hashlib.sha256(
                    jar.read_bytes()
                ).hexdigest()
        run("bash", "scripts/services.sh", "stop")
        compose = ["docker", "compose"]
        if args.backend == "mall":
            compose += ["--profile", "mall"]
        run(*compose, "up", "-d", "--wait")
        if args.backend == "mall":
            run("uv", "run", "--locked", "python", "scripts/install-cart-schema.py")
            run(
                "uv",
                "run",
                "--locked",
                "python",
                "scripts/install-return-query-schema.py",
            )
            from .dataset import connect, install_merchant_schema

            with connect() as mall, mall.cursor() as cursor:
                install_merchant_schema(cursor)
                mall.commit()
        run("uv", "run", "--locked", "alembic", "upgrade", "head")
        from .policy import ingest
        from .reference import seed as seed_reference

        seed_reference()
        print("active policy clauses", ingest())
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
        from .doctor import active

        if active() == "mall":
            print(json.dumps(seed_mall(), indent=2))
            from .catalog_attributes import backfill

            print(json.dumps(backfill(), ensure_ascii=False))
    elif args.cmd == "eval":
        import asyncio

        sys.path.insert(0, str(ROOT))
        try:
            if args.suite == "v2":
                from evals.v2.runner import campaign

                campaign(
                    args.split,
                    args.variant,
                    args.repeat,
                    expect_model=args.expect_model,
                    only=args.only,
                )
            else:
                from evals.runner import campaign

                asyncio.run(campaign(args.split, args.variant, args.repeat))
        except RuntimeError as exc:
            sys.exit(str(exc))
    elif args.cmd == "verify":
        run("uv", "run", "--locked", "pytest", "-q", "tests")
    elif args.cmd == "doctor":
        from .doctor import run as diagnose

        sys.exit(diagnose())
    elif args.cmd == "preflight":
        import asyncio
        from .preflight import check

        try:
            print(asyncio.run(check()))
        except RuntimeError as exc:
            sys.exit(str(exc))
    elif args.cmd == "report":
        sys.path.insert(0, str(ROOT))
        from evals.report import generate

        print("历史评测报告数", len(generate()))
        from evals.v2.report import generate as generate_v2

        print("V2 实际运行报告数", len(generate_v2()))
        path = ROOT / "docs/ACCEPTANCE.md"
        if not path.is_file():
            sys.exit("验收报告尚未生成")
        print(path.read_text())
