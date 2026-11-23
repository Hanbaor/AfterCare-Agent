import asyncio
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx

from aftercare.client import client
from aftercare.config import ROOT
from aftercare.dataset import connect
from conftest import fixture_order, signed, invoke


def wait_ready(url, expected):
    for _ in range(240):
        try:
            if httpx.get(url, timeout=1).status_code == expected:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"服务未就绪 {url}")


def test_response_loss_restart():
    order, item = fixture_order("mall")
    receipts = []

    class DropReply(BaseHTTPRequestHandler):
        def do_POST(self):
            assert self.path in {"/returns", "/returns/eligibility"}
            data = self.rfile.read(int(self.headers["Content-Length"]))
            r = httpx.post(
                "http://127.0.0.1:18785/agent-bridge/v1" + self.path,
                headers={
                    k: self.headers[k]
                    for k in ("X-Bridge-Key", "X-Member", "Content-Type")
                },
                content=data,
            )
            r.raise_for_status()
            if self.path == "/returns/eligibility":
                self.send_response(r.status_code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(r.content)
                return
            receipts.append(str(r.json()["application_ref"]))
            self.connection.shutdown(socket.SHUT_RDWR)
            self.connection.close()

        def log_message(self, *args):
            pass

    with (
        ThreadingHTTPServer(("127.0.0.1", 0), DropReply) as proxy,
        signed("demo6", "mall") as user,
    ):
        threading.Thread(target=proxy.serve_forever, daemon=True).start()
        p = invoke(
            user,
            "prepare_return_application",
            order_item_ref=item,
            reason_code="QUALITY",
            reason="核验提交后失联",
        )
        ref = p["action_ref"]
        assert user.post(
            "/api/confirm/" + ref,
            json={"version": p["version"], "hash": p["hash"], "approve": True},
        ).is_success
        env = dict(
            os.environ, AFTERCARE_MALL_BRIDGE=f"http://127.0.0.1:{proxy.server_port}"
        )
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "aftercare.mcp_service:app",
                "--port",
                str(port),
                "--no-access-log",
            ],
            env=env,
        )
        try:
            url = f"http://127.0.0.1:{port}/mcp"
            wait_ready(url, 401)

            async def submit():
                async with client("demo6", "mall", url=url) as sdk:
                    r = await sdk.call_tool(
                        "commit_return_application", {"action_ref": ref}
                    )
                    assert r.structured_content["data"]["state"] == "UNKNOWN", r

            asyncio.run(submit())
            assert len(receipts) == 1, (
                "The fault must occur AFTER a real merchant commit"
            )
            before = (ROOT / ".runtime/worker.pid").read_text().strip()
            subprocess.run(["bash", "scripts/services.sh", "stop"], check=True)
        finally:
            proc.terminate()
            proc.wait(timeout=20)
            proxy.shutdown()
            subprocess.run(["bash", "scripts/services.sh", "start"], check=True)
        after = (ROOT / ".runtime/worker.pid").read_text().strip()
        assert before != after
        wait_ready("http://127.0.0.1:18782/health", 200)
        wait_ready("http://127.0.0.1:8780/api/me", 401)
        for _ in range(120):
            result = user.get("/api/confirm/" + ref).json()
            if result["state"] == "SUCCEEDED":
                break
            time.sleep(0.5)
        assert result["application"] == receipts[0] and result["state"] == "SUCCEEDED"
        with connect() as c, c.cursor() as q:
            q.execute(
                "SELECT COUNT(*),MIN(id) FROM oms_order_return_apply WHERE order_id=%s",
                (order,),
            )
            count, aid = q.fetchone()
            assert count == 1 and str(aid) == receipts[0]
        if evidence_path := os.getenv("AFTERCARE_RECOVERY_EVIDENCE"):
            output = Path(evidence_path)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                json.dumps(
                    {
                        "action": ref,
                        "lost_application": receipts[0],
                        "recovered_application": result["application"],
                        "before": "UNKNOWN",
                        "after": result["state"],
                        "worker_before": before,
                        "worker_after": after,
                        "mysql_rows": count,
                    },
                    indent=2,
                )
                + "\n"
            )
        print(
            "dropped Java receipt",
            receipts[0],
            "action",
            ref,
            "worker",
            before,
            "->",
            after,
            "mysql count",
            count,
        )
