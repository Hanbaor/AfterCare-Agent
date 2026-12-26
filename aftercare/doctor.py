import asyncio
import os
import platform
import shutil
import subprocess
import sys
from importlib.metadata import version

import httpx

from alembic.config import Config
from alembic.script import ScriptDirectory

from .client import client
from .config import ROOT
from .db import db, scope
from .commerce import Shop
from .policy import encoder, RULES


def active():
    f = ROOT / ".runtime/active-shop"
    return f.read_text().strip() if f.exists() else os.getenv("BACKEND", "mall")


def run():
    shop = active()
    print(
        os.environ.get("WSL_DISTRO_NAME") or platform.system(),
        platform.release(),
        ROOT,
        sys.version,
    )
    failed = []

    def check(name, fn):
        try:
            print("passed", name, fn())
        except Exception as exc:
            print("blocked", name, type(exc).__name__, str(exc)[:140])
            failed.append(name)

    def binary(name):
        path = shutil.which(name)
        if not path or path.startswith("/mnt/"):
            raise ValueError("缺少 Linux 工具")
        return (
            path + " " + subprocess.check_output([name, "--version"], text=True).strip()
        )

    for exe in ("uv", "git", "node", "npm", "docker"):
        check(exe, lambda e=exe: binary(e))
    for pkg in ("mcp", "langgraph", "fastapi", "psycopg", "onnxruntime"):
        print(pkg, version(pkg))
    check(
        "Docker Compose",
        lambda: subprocess.check_output(
            ["docker", "compose", "version"], text=True
        ).strip(),
    )

    def tables():
        with db() as c:
            r = c.execute(
                "SELECT (SELECT version_num FROM alembic_version) revision,(SELECT count(*) FROM policy WHERE shop=%s AND version=%s) clauses",
                (shop, RULES[shop]["version"]),
            ).fetchone()
        head = ScriptDirectory.from_config(
            Config(str(ROOT / "alembic.ini"))
        ).get_current_head()
        import json

        required = {
            r["clause"]
            for r in json.loads((ROOT / "data/policies/clauses.json").read_text())
        }
        with db() as c:
            found = {
                r["clause"]
                for r in c.execute(
                    "SELECT clause FROM policy WHERE shop=%s AND version=%s",
                    (shop, RULES[shop]["version"]),
                ).fetchall()
            }
        assert r["revision"] == head and required <= found, r
        return {**r, "policy_version": RULES[shop]["version"]}

    check("PostgreSQL / 政策库", tables)
    check("固定 BGE 权重", lambda: encoder()[1].get_providers())

    def http(url):
        r = httpx.get(url, timeout=5)
        r.raise_for_status()
        return r.status_code

    for url in ("http://localhost:8780/", "http://localhost:18782/health"):
        check(url, lambda u=url: http(u))
    check("商店订单", lambda: len(Shop(scope("demo1", shop)).search()))

    async def discover():
        async with client("demo1", shop) as sdk:
            tools = (await sdk.list_tools()).tools
            required = {
                "get_shop_capabilities",
                "search_orders",
                "search_products",
                "compare_products",
                "browse_shopping_ideas",
                "get_cart",
                "apply_cart_command",
                "get_cart_command",
                "prepare_cart_addition",
                "get_order_service_status",
                "append_service_message",
                "get_product",
                "cancel_return_draft",
                "get_order",
                "search_after_sales_policy",
                "check_return_eligibility",
                "list_after_sales",
                "prepare_return_application",
                "get_action",
                "commit_return_application",
                "get_after_sales_application",
                "create_handoff",
                "create_service_request",
                "list_service_requests",
                "get_service_request",
            }
            missing = required - {tool.name for tool in tools}
            if missing:
                raise ValueError("缺少业务工具：" + ", ".join(sorted(missing)))
            return {"count": len(tools), "required_present": True}

    check("MCP 工具发现", lambda: asyncio.run(discover()))
    if not all(os.getenv(k) for k in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")):
        failed.append("模型配置")
        print("blocked 模型配置")
    else:
        print("configured 模型配置，真实调用见 preflight")
    return int(bool(failed))
