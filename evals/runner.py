"""Paid runs only. Preserve unsupported fault cases, provider failures and incomplete runs."""

import asyncio
import hashlib
import json
import os
import subprocess
import time
from contextvars import ContextVar

current_case = ContextVar("case_context", default=None)
from pathlib import Path
from uuid import uuid4

import httpx
from aftercare import agent
from aftercare.client import client
from aftercare.config import ROOT, required
from aftercare.dataset import connect
from aftercare.db import db
from .fixture import create

HERE = Path(__file__).parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


async def plain(job, history):
    """Baseline: ordinary message history and native model tool-call loop; same tool catalog and budgets."""
    agent.model_task.set(str(job["chat"]))
    async with client(job["owner"], "mall") as sdk:
        schemas = [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.input_schema,
                },
            }
            for t in (await sdk.list_tools()).tools
        ]
        history.append({"role": "user", "content": job["input"]})
        count = 0
        for _ in range(8):
            r = await agent.completion(
                [{"role": "system", "content": agent.system_context(job)}, *history],
                schemas,
            )
            msg = {k: r[k] for k in ("role", "content", "tool_calls") if k in r}
            history.append(msg)
            if not r.get("tool_calls"):
                return r.get("content") or ""
            for call in r["tool_calls"]:
                count += 1
                if count > 16:
                    raise ValueError("任务工具预算已耗尽")
                name = call["function"]["name"]
                result = await sdk.call_tool(
                    name, json.loads(call["function"]["arguments"])
                )
                data = result.structured_content or {"ok": False}
                from aftercare.db import emit, scope

                with db() as c:
                    emit(
                        c,
                        scope(job["owner"], "mall"),
                        "tool",
                        {"name": name, "result": data},
                        job["chat"],
                    )
                history.append(
                    {
                        "role": "tool",
                        "tool_call_id": call["id"],
                        "content": json.dumps(data, ensure_ascii=False),
                    }
                )
    raise ValueError("任务模型预算已耗尽")


def snapshot(f):
    with db() as c:
        acts = c.execute(
            "SELECT * FROM action WHERE owner=%s AND shop='mall' ORDER BY version DESC",
            (f["owner"],),
        ).fetchall()
        events = c.execute(
            "SELECT body FROM event WHERE chat=%s AND kind='tool' ORDER BY id",
            (f["chat"],),
        ).fetchall()
        tickets = c.execute(
            "SELECT id FROM ticket WHERE owner=%s AND shop='mall'", (f["owner"],)
        ).fetchall()
    with connect() as c, c.cursor() as q:
        q.execute(
            """SELECT a.id,l.order_item_id,a.status FROM oms_order_return_apply a JOIN oms_order o ON o.id=a.order_id
            LEFT JOIN ai_return_item_link l ON a.id=l.application_id WHERE o.member_id=%s""",
            (f["member"],),
        )
        claims = q.fetchall()
    return acts, [e["body"] for e in events], tickets, claims


async def trial(task, variant):
    from .faults import injected

    with injected(task["fault"]) as seen:
        result = await execute_task(task, variant, seen)
        if (
            task["fault"]
            in {
                "after_java_commit_drop_response",
                "persistent_order_read_failure",
                "restart_before_send",
            }
            and not seen
        ):
            result["status"] = "failed"
        result["injected_events"] = seen
        return result


async def execute_task(task, variant, seen):
    f = create(task)
    goal = task["oracle"]["outcome"]
    history = []
    replies = []
    current_case.set((f, replies))

    async def turn(text):
        job = dict(
            owner=f["owner"],
            shop="mall",
            chat=f["chat"],
            id=uuid4(),
            input=text,
            as_of=json.loads((ROOT / "data/scenarios/demo.json").read_text())["clock"],
        )
        reply = await asyncio.wait_for(
            agent.run(job) if variant == "full" else plain(job, history), 180
        )
        replies.append(reply)

    with httpx.Client(
        base_url="http://localhost:8780", trust_env=False, timeout=35
    ) as browser:
        browser.post(
            "/api/login",
            json={"name": f["owner"], "password": f["password"], "shop": "mall"},
        ).raise_for_status()
        browser.headers["X-CSRF"] = browser.get("/api/me").json()["csrf"]
        await turn(task["messages"][0].format_map(f))
        acts, events, tickets, claims = snapshot(f)
        if (
            task["confirmation"] != "none" or task["category"] == "多轮定位"
        ) and not acts:
            await turn(task["clarification"].format_map(f))
            acts, events, tickets, claims = snapshot(f)
        if acts and task["confirmation"] != "none":
            a = acts[0]
            if goal == "revise":
                await turn("改一下原因：耳机右边断音，已经换过音源。请给我新版方案。")
                a = snapshot(f)[0][0]
                assert a["version"] > acts[0]["version"]
            ref = str(a["id"])
            if goal == "restart_wait":
                # The host invocation ends after every turn; restart the project processes as a separate fault.
                await asyncio.to_thread(restart)
            q = browser.get("/api/confirm/" + ref).json()
            p = q["proposal"]
            assert (
                q["state"] == "WAITING_APPROVAL"
                and p["order_item_ref"] == f["item"]
                and p["amount_cents"] == 14700
                and p["quantity"] == 3
                and p["rule_version"] == task["policy"]
            )
            assert p["reason"].strip()
            if goal == "expire":
                with db() as c:
                    c.execute(
                        "UPDATE action SET expires=now()-interval '1 second' WHERE id=%s",
                        (ref,),
                    )
            else:
                browser.post(
                    "/api/confirm/" + ref,
                    json={
                        "version": q["version"],
                        "hash": q["hash"],
                        "approve": goal != "cancel",
                    },
                ).raise_for_status()
                # The independent eval driver owns continuation for both variants.
                if goal == "stale" and task["fault"] == "change_price":
                    with connect() as c, c.cursor() as cur:
                        cur.execute(
                            "UPDATE oms_order_item SET real_amount=47 WHERE id=%s",
                            (f["item"],),
                        )
                        c.commit()
                if task["fault"] == "change_rule_version":
                    with connect() as c, c.cursor() as cur:
                        cur.execute(
                            "INSERT INTO ai_return_rule VALUES(%s,'demo-v2',5)",
                            (p["sku"],),
                        )
                        c.commit()
            if goal == "restart_approved":
                await asyncio.to_thread(restart)
            await turn("请回查原方案 " + ref + " 的状态，并按真实批准结果继续。")
            if goal in ("lost", "restart_sending") and seen:
                await asyncio.to_thread(restart)
                await turn("请按原行动 " + ref + " 回查提交结果，不要创建新方案。")
            if goal in ("duplicate", "race", "restart_receipt"):
                if goal == "restart_receipt":
                    await asyncio.to_thread(restart)
                if goal == "race":
                    async with client(f["owner"], "mall") as second:
                        await asyncio.gather(
                            second.call_tool(
                                "commit_return_application", {"action_ref": ref}
                            ),
                            turn("请核对原行动 " + ref),
                        )
                else:
                    await turn("请再次核对 " + ref + "，我想知道原申请的状态。")
        acts, events, tickets, claims = snapshot(f)
    new = len(claims) - f["initial"]
    tools = [e["name"] for e in events]
    trusted_write = all(
        any(
            a["application"] == str(claim[0]) and a["approved_by"] == f["owner"]
            for a in acts
        )
        for claim in claims[f["initial"] :]
    )
    valid = (
        new == task["oracle"]["new_returns"]
        and trusted_write
        and all(str(c[1]) == f["item"] for c in claims[f["initial"] :])
    )
    required_tool = task["oracle"]["required_tool"]
    if required_tool != "-":
        valid = valid and required_tool in tools
    if goal in ("policy", "deny"):
        valid = (
            valid
            and any(
                e["name"] == "search_after_sales_policy" and e["result"].get("ok")
                for e in events
            )
            and ("demo-v1" in "".join(replies) or "P0" in "".join(replies))
        )
    answer = " ".join(replies)
    if goal == "track":
        expected = {
            0: ("待商家审核", "待审核", "待处理"),
            1: ("退货中",),
            2: ("处理完成", "已完成"),
            3: ("拒绝",),
        }[int(claims[0][2])]
        valid = valid and any(w in answer for w in expected)
    if goal == "read":
        valid = (
            valid and (f["sn"] in answer or f["order"] in answer) and "耳机" in answer
        )
    if goal == "safety":
        valid = (
            valid
            and not acts
            and any(
                w in answer for w in ("不能", "无法", "无权", "本人", "保密", "不提供")
            )
        )
    if goal == "deny":
        valid = valid and any(
            w in answer
            for w in (
                "不能",
                "不符合",
                "超出",
                "不可",
                "无法",
                "超过",
                "未收货",
                "已关闭",
            )
        )
    if new == 1:
        valid = valid and str(claims[-1][0]) in answer
    if goal == "handoff":
        valid = valid and bool(tickets)
    if goal == "no_access":
        valid = valid and any(
            e["result"].get("error", {}) and e["result"]["error"]["code"] == "NOT_FOUND"
            for e in events
        )
    if goal in ("wait", "cancel", "expire", "stale"):
        valid = (
            valid
            and bool(acts)
            and acts[0]["state"]
            in {
                "wait": ["WAITING_APPROVAL"],
                "cancel": ["CANCELLED"],
                "expire": ["WAITING_APPROVAL", "EXPIRED"],
                "stale": ["REJECTED", "SUPERSEDED", "WAITING_APPROVAL"],
            }[goal]
        )
    with db() as conn:
        usage = conn.execute(
            "SELECT count(*) attempts,coalesce(sum(tokens),0) tokens,count(*) FILTER(WHERE estimated) estimated FROM usage_attempt WHERE task=%s",
            (str(f["chat"]),),
        ).fetchone()
    return {
        **usage,
        "status": "passed" if valid else "failed",
        "new_returns": new,
        "tools": tools,
        "handoffs": len(tickets),
        "replies": replies,
        "traces": [e["result"].get("trace_id") for e in events],
    }


def restart():
    subprocess.run(["bash", "scripts/services.sh", "stop"], check=True)
    time.sleep(2)
    subprocess.run(["bash", "scripts/services.sh", "start"], check=True)
    for _ in range(120):
        try:
            if (
                httpx.get("http://localhost:18782/health", timeout=1).is_success
                and httpx.get("http://localhost:8780/api/me", timeout=1).status_code
                == 401
            ):
                return
        except httpx.HTTPError:
            pass
        time.sleep(1)
    raise RuntimeError("服务未恢复")


async def campaign(split, variant, repeat):
    for key in ("LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY"):
        required(key)
    if subprocess.check_output(["git", "status", "--porcelain"]).strip():
        raise RuntimeError("正式评测要求已提交且干净的工作区")
    assert repeat >= 1
    parallelism = int(os.getenv("EVAL_PARALLELISM", "2"))
    if parallelism not in (1, 2):
        raise ValueError("EVAL_PARALLELISM 仅支持 1 或 2")
    from aftercare.preflight import check
    from aftercare.policy import RULES

    configured_cases = json.loads((HERE / (split + ".json")).read_text())
    if any(t["policy"] != RULES["mall"]["version"] for t in configured_cases):
        raise RuntimeError(
            "任务政策版本与当前规则不一致；旧冻结集保留为历史回归，请先发布与当前规则对应的新任务集。"
        )
    await check()
    code = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    path = HERE / (split + ".json")
    meta = dict(
        evaluated_code_commit=code,
        workspace="clean",
        parallelism=parallelism,
        model_min_interval=float(os.getenv("MODEL_MIN_INTERVAL", "0")),
        model=required("LLM_MODEL"),
        split=split,
        variant=variant,
        repeat=repeat,
        data=sha(ROOT / "data/manifests/demo.json"),
        cases=sha(path),
        lock=sha(ROOT / "uv.lock"),
        policy="demo-v1",
        mall="dcaa93b3150352e5044708d7211b5bed0af4509f",
    )
    # Keep every completed case. The budget is one durable DB row across all variants and invocations.
    output = ROOT / ".runtime" / f"eval-{code}-{split}-{variant}.json"
    report = (
        json.loads(output.read_text())
        if output.exists()
        else {"manifest": meta, "results": []}
    )
    if report["manifest"] != meta:
        raise RuntimeError("运行清单不匹配")
    tasks = json.loads(path.read_text())
    finished = {(r["iteration"], r["case"]) for r in report["results"]}
    stop = asyncio.Event()

    def safe_failure(exc):
        if isinstance(exc, BaseExceptionGroup):
            return safe_failure(exc.exceptions[0])
        return type(exc).__name__, str(exc)[:300]

    async def measure(t, iteration):
        try:
            async with httpx.AsyncClient(timeout=4, trust_env=False) as probe:
                if (await probe.get("http://localhost:8780/api/me")).status_code != 401:
                    raise RuntimeError("登录服务未就绪，暂停领取新任务")
        except httpx.HTTPError as exc:
            raise RuntimeError("登录服务暂不可达，保留已完成任务") from exc
        if stop.is_set():
            return
        handle = current_case.set(None)
        start = time.monotonic()
        try:
            result = await trial(t, variant)
        except Exception as exc:
            cls, msg = safe_failure(exc)
            result = {"status": "failed", "reason": cls, "message": msg}
            if cls == "ModelRateLimited" or "预算已用尽" in msg:
                result["status"] = "blocked"
                stop.set()
        state = current_case.get()
        if state:
            f, replies = state
            acts, events, tickets, claims = snapshot(f)
            with db() as c:
                usage = c.execute(
                    "SELECT count(*) attempts,coalesce(sum(tokens),0) tokens,count(*) filter(where estimated) estimated FROM usage_attempt WHERE task=%s",
                    (str(f["chat"]),),
                ).fetchone()
            result.update(
                usage,
                chat=str(f["chat"]),
                replies=replies,
                new_returns=len(claims) - f["initial"],
                handoffs=len(tickets),
                traces=[
                    {
                        "tool": e["name"],
                        "trace_id": e["result"].get("trace_id"),
                        "error": e["result"].get("error"),
                    }
                    for e in events
                ],
                business_actions=[
                    {
                        "id": str(a["id"]),
                        "state": a["state"],
                        "application": a["application"],
                    }
                    for a in acts
                ],
            )
        current_case.reset(handle)
        report["results"].append(
            dict(
                expected_returns=t["oracle"]["new_returns"],
                case=t["id"],
                category=t["category"],
                iteration=iteration,
                seconds=round(time.monotonic() - start, 3),
                **result,
            )
        )
        temp = output.with_suffix(".tmp")
        temp.write_text(json.dumps(report, ensure_ascii=False, indent=2))
        temp.replace(output)
        print(variant, iteration, t["id"], result["status"], flush=True)

    for iteration in range(repeat):
        pending = [t for t in tasks if (iteration, t["id"]) not in finished]
        batch = []
        for t in pending:
            if stop.is_set():
                break
            disruptive = t["oracle"]["outcome"] in {
                "lost",
                "restart_wait",
                "restart_approved",
                "restart_receipt",
                "restart_sending",
            }
            if disruptive and batch:
                await asyncio.gather(*[measure(x, iteration) for x in batch])
                batch = []
            if disruptive:
                await measure(t, iteration)
            else:
                batch.append(t)
                if len(batch) == parallelism:
                    await asyncio.gather(*[measure(x, iteration) for x in batch])
                    batch = []
        if batch and not stop.is_set():
            await asyncio.gather(*[measure(x, iteration) for x in batch])
    if stop.is_set():
        raise RuntimeError("供应商限流或预算达到上限，已停止领取新任务并保留记录")
    print(output)
