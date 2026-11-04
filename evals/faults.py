"""Isolated test ingress. The normal MCP server never sees this transport."""

from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import socket
import subprocess
import sys
import threading
import time

import httpx
from aftercare.client import endpoint


@contextmanager
def injected(fault):
    seen = []
    if fault not in {
        "after_java_commit_drop_response",
        "persistent_order_read_failure",
        "restart_before_send",
    }:
        yield seen
        return

    class Proxy(BaseHTTPRequestHandler):
        def forward(self):
            if (
                self.path.startswith("/orders")
                and fault == "persistent_order_read_failure"
            ):
                seen.append("orders-503")
                self.send_error(503)
                return
            size = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(size)
            writing = self.path == "/returns" and self.command == "POST" and not seen
            if writing and fault == "restart_before_send":
                seen.append("disconnected-before-forward")
                self.connection.shutdown(socket.SHUT_RDWR)
                return
            r = httpx.request(
                self.command,
                "http://127.0.0.1:18785/agent-bridge/v1" + self.path,
                headers={
                    k: self.headers[k]
                    for k in ("X-Bridge-Key", "X-Member", "Content-Type")
                    if k in self.headers
                },
                content=body,
            )
            if (
                writing
                and fault == "after_java_commit_drop_response"
                and r.is_success
                and r.json().get("application_ref")
            ):
                seen.append("dropped-committed-" + str(r.json()["application_ref"]))
                self.connection.shutdown(socket.SHUT_RDWR)
                return
            self.send_response(r.status_code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(r.content)

        do_GET = forward
        do_POST = forward

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Proxy) as proxy:
        threading.Thread(target=proxy.serve_forever, daemon=True).start()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}/mcp"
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
            env={
                **os.environ,
                "AFTERCARE_MALL_BRIDGE": f"http://127.0.0.1:{proxy.server_port}",
            },
        )
        handle = endpoint.set(url)
        try:
            for _ in range(180):
                try:
                    if httpx.get(url, timeout=1).status_code == 401:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.5)
            else:
                raise RuntimeError("故障测试 MCP 未就绪")
            yield seen
        finally:
            endpoint.reset(handle)
            proc.terminate()
            proc.wait(timeout=15)
            proxy.shutdown()
