import json, os, secrets, shutil, subprocess, sys, tempfile, time
from pathlib import Path
import httpx
from aftercare.config import ROOT
from aftercare.dsh_runtime import runtime
from aftercare.db import db
from aftercare.dataset import connect

sys.path.insert(0, str(ROOT / "tests"))
from conftest import signed, fixture_order

HERE = Path(__file__).resolve().parent


def main():
    code_commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True
    ).strip()
    order, item = fixture_order("mall")
    work = Path(tempfile.mkdtemp(prefix="aftercare-dsh-work-"))
    gate = secrets.token_urlsafe(32)
    with signed("demo6", "mall") as user:
        token = user.post("/api/tool-token", json={}).json()["token"]
        env = {k: os.environ[k] for k in ("HOME", "PATH", "LANG") if k in os.environ}
        env.update(
            DSH_HOME=str(work / "home"),
            DSH_GATE_TOKEN=gate,
            MCP_TOKEN=token,
            DSH_TELEMETRY_ENABLED="false",
        )
        node = (
            subprocess.check_output(["volta", "which", "node"], text=True).strip()
            if shutil.which("volta")
            else shutil.which("node")
        )
        cmd = [
            node,
            str(runtime() / "node_modules/@deepseek-ai/dsh/lib/bin.js"),
            "--profile",
            "headless",
            "--patch",
            str(HERE / "headless.patch.yml"),
            "--json",
        ]
        events = []
        with (ROOT / ".runtime/native-dsh-gateway.log").open("w") as log:
            server = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "gateway:app",
                    "--app-dir",
                    str(HERE),
                    "--port",
                    "18891",
                    "--no-access-log",
                ],
                env={**os.environ, "DSH_GATE_TOKEN": gate},
                stdout=log,
                stderr=log,
            )
            try:
                for _ in range(80):
                    try:
                        if httpx.get(
                            "http://127.0.0.1:18891/openapi.json", timeout=1
                        ).is_success:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.5)

                def run(prompt, resume=None):
                    out = subprocess.run(
                        cmd + (["--session-id", resume] if resume else []) + [prompt],
                        cwd=work,
                        env=env,
                        capture_output=True,
                        text=True,
                        timeout=240,
                    )
                    # Never persist private reasoning or credentials. Only business events are retained.
                    for line in out.stdout.splitlines():
                        try:
                            e = json.loads(line)
                        except ValueError:
                            continue
                        if e.get("type") in (
                            "tool_call",
                            "final",
                            "session",
                            "error",
                            "status",
                        ):
                            events.append(e)
                    (ROOT / ".runtime/native-dsh-events.json").write_text(
                        json.dumps(events, ensure_ascii=False, indent=2)
                    )
                    if out.returncode:
                        raise RuntimeError(
                            f"DSH headless exit {out.returncode}; see the filtered session events"
                        )

                run(
                    f"请通过工具查询订单号 QA{order} 并获取明细，蓝色耳机右侧无声，请准备这条明细的整项退货方案。暂时不要提交。"
                )
                clarification_used = False
                with db() as c:
                    row = c.execute(
                        "SELECT * FROM action WHERE owner='demo6' AND shop='mall' AND item=%s ORDER BY created DESC LIMIT 1",
                        (item,),
                    ).fetchone()
                if not row:
                    # One bounded user clarification in the same persisted DSH session.
                    # No tool is selected by this driver and no expected item reference is provided.
                    session_id = next(
                        e["sessionId"]
                        for e in reversed(events)
                        if e.get("type") == "session"
                    )
                    clarification_used = True
                    run(
                        "退货原因是质量问题，详细说明就是蓝色耳机右侧无声。请按刚才查到的那一项准备整项退货申请方案，先不要提交。",
                        resume=session_id,
                    )
                    with db() as c:
                        row = c.execute(
                            "SELECT * FROM action WHERE owner='demo6' AND shop='mall' AND item=%s ORDER BY created DESC LIMIT 1",
                            (item,),
                        ).fetchone()
                assert row and row["state"] == "WAITING_APPROVAL", (
                    "DSH did not prepare a proposal after one user clarification"
                )
                ref = str(row["id"])
                p = user.get("/api/confirm/" + ref).json()
                assert (
                    p["proposal"]["amount_cents"] == 14700
                    and p["proposal"]["order_item_ref"] == item
                )
                user.post(
                    "/api/confirm/" + ref,
                    json={"hash": p["hash"], "version": p["version"], "approve": True},
                ).raise_for_status()
                run(
                    f"回查当前顾客原行动 {ref}。若已获网页批准，通过 commit_return_application 提交原行动，再查实际申请，告知编号和状态。"
                )
                for _ in range(60):
                    try:
                        result = user.get("/api/confirm/" + ref).json()
                        break
                    except httpx.TransportError:
                        time.sleep(1)
                else:
                    raise RuntimeError("confirmation service unavailable after DSH run")
                submit_continuation = False
                if result["state"] == "APPROVED":
                    submit_continuation = True
                    session_id = next(
                        e["sessionId"]
                        for e in reversed(events)
                        if e.get("type") == "session"
                    )
                    run(
                        "请现在实际提交已获得网页批准的原行动，不用再次征求批准。取得真实提交结果后告知我。",
                        resume=session_id,
                    )
                    result = user.get("/api/confirm/" + ref).json()
                assert result["state"] == "SUCCEEDED", result["state"]
                receipt_continuation = False
                if not any(
                    e.get("type") == "tool_call"
                    and e.get("tool") == "mcp__aftercare__get_after_sales_application"
                    for e in events
                ):
                    receipt_continuation = True
                    session_id = next(
                        e["sessionId"]
                        for e in reversed(events)
                        if e.get("type") == "session"
                    )
                    run(
                        "请从商城回查刚才实际申请的当前状态和申请编号。",
                        resume=session_id,
                    )
                assert any(
                    e.get("type") == "tool_call"
                    and e.get("tool") == "mcp__aftercare__get_after_sales_application"
                    for e in events
                ), "DSH did not read the receipt"
                with connect() as c, c.cursor() as q:
                    q.execute(
                        "SELECT id FROM oms_order_return_apply WHERE order_id=%s",
                        (order,),
                    )
                    assert q.fetchall() == ((int(result["application"]),),)
                print(
                    json.dumps(
                        {
                            "code_commit": code_commit,
                            "status": "passed",
                            "user_clarifications": int(clarification_used),
                            "submit_continuation": submit_continuation,
                            "receipt_continuation": receipt_continuation,
                            "automatic_completion": not (
                                clarification_used
                                or submit_continuation
                                or receipt_continuation
                            ),
                            "model": "Qwen/Qwen3-8B",
                            "host": "DSH headless",
                            "order": order,
                            "action": ref,
                            "application": result["application"],
                            "events": events,
                        },
                        default=str,
                        ensure_ascii=False,
                        indent=2,
                    )
                )
            finally:
                server.terminate()
                server.wait(timeout=15)


if __name__ == "__main__":
    main()
