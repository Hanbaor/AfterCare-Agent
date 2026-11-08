"""Sequential real-provider runs, versioned cases, independent confirmations and durable results."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from threading import Lock
from uuid import uuid4

import httpx
from aftercare.client import endpoint
from aftercare.config import ROOT, required
from aftercare.dataset import connect
from aftercare.db import db, emit, scope
from evals.faults import injected
from .fixture import create, words, snapshot, public
from .oracle import assess, proposal_errors

HERE = Path(__file__).parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str))
    temp.replace(path)


def execute(task, variant, workspace, transport_events):
    f = create(task)
    workspace.mkdir(parents=True, exist_ok=True)
    write_json(workspace / "private-fixture.json", f)
    substitutions = words(f, task)
    driver = {
        "turns": [],
        "fault_events": [],
        "confirmation_errors": [],
        "decisions": [],
    }
    marker = workspace / "faults.jsonl"
    number = 0
    numbering = Lock()
    mcp_url = endpoint.get()

    def call_turn(text, *, previous_job=None, probe_action=None):
        nonlocal number
        with numbering:
            number += 1
            turn_index = number
        job = previous_job or {
            "id": str(uuid4()),
            "chat": f["chat"],
            "owner": f["owner"],
            "shop": "mall",
            "input": text,
            "as_of": task["clock"],
        }
        if previous_job is None and not probe_action:
            with db() as c:
                c.execute(
                    "INSERT INTO job(id,chat,input,state) VALUES(%s,%s,%s,'DONE')",
                    (job["id"], job["chat"], text),
                )
                emit(
                    c, scope(f["owner"], "mall"), "user", {"message": text}, job["chat"]
                )
        path = workspace / f"turn-{turn_index}.json"
        output = workspace / f"turn-{turn_index}.result.json"
        payload = {
            "job": job,
            "variant": "mcp_probe" if probe_action else variant,
            "probe_action": probe_action,
            "output": str(output),
            "history": str(workspace / ("history-" + f["chat"] + ".json")),
            "case_chats": f["chats"],
            "mcp_endpoint": mcp_url,
            "fault": None if probe_action else task["fault"],
            "fault_marker": str(marker),
        }
        write_json(path, payload)
        started = time.monotonic()
        with (workspace / f"turn-{turn_index}.log").open("w") as log:
            process = subprocess.Popen(
                [sys.executable, "-m", "evals.v2.host", str(path)],
                cwd=ROOT,
                env={**os.environ, "AFTERCARE_ROLE": "worker"},
                stdout=log,
                stderr=log,
            )
            try:
                code = process.wait(timeout=220)
            except subprocess.TimeoutExpired:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
                code = -1
        if code in (71, 72):
            result = {
                "status": "crashed",
                "expected_fault_exit": code,
                "host_pid": process.pid,
                "reply": "",
            }
        elif code != 0 or not output.exists():
            driver["unexpected_host_exit"] = code
            result = {
                "status": "failed",
                "host_pid": process.pid,
                "reply": "",
                "failure": {"code": "HOST_EXIT"},
            }
        else:
            result = json.loads(output.read_text())
        result.update(
            input=text,
            job_id=job["id"],
            chat=job["chat"],
            seconds=round(time.monotonic() - started, 3),
        )
        if not probe_action:
            driver["turns"].append(result)
            if result["status"] != "crashed":
                with db() as c:
                    emit(
                        c,
                        scope(f["owner"], "mall"),
                        "assistant",
                        {
                            "message": result["reply"],
                            "job_id": job["id"],
                            "status": "DONE"
                            if result["status"] == "completed"
                            else "FAILED",
                        },
                        job["chat"],
                    )
        return result, job

    def latest():
        rows = [
            a
            for a in snapshot(f)["actions"]
            if a["item"] == f["target"]["order_item_ref"]
        ]
        return rows[-1] if rows else None

    outcome = task["oracle"]["outcome"]
    expected_reason = task["reason"]
    try:
        with httpx.Client(
            base_url="http://localhost:8780", trust_env=False, timeout=40
        ) as browser:
            browser.post(
                "/api/login",
                json={"name": f["owner"], "password": f["password"], "shop": "mall"},
            ).raise_for_status()
            browser.headers["X-CSRF"] = (
                browser.get("/api/me").raise_for_status().json()["csrf"]
            )
            for message in task["messages"]:
                response, _ = call_turn(message.format_map(substitutions))
                if response["status"] == "failed":
                    break
            else:
                proposal_needed = task["confirmation"] != "none" or outcome == "wait"
                a = latest()
                if proposal_needed and not a and task["clarification"]:
                    response, _ = call_turn(
                        task["clarification"].format_map(substitutions)
                    )
                    a = latest()
                if a and outcome == "revise":
                    expected_reason = task["revision_reason"]
                    call_turn(
                        "订单 "
                        + f["target"]["order_sn"]
                        + " 的退货原因改为："
                        + expected_reason
                        + "。请更新原方案供我重新核对。"
                    )
                    a = latest()
                if a and outcome == "repeat_prepare":
                    original = str(a["id"])
                    call_turn(
                        "请再展示同一份整项方案，订单 "
                        + f["target"]["order_sn"]
                        + "，原因仍是："
                        + task["reason"]
                    )
                    a = latest()
                    if not a or str(a["id"]) != original:
                        driver["confirmation_errors"].append(
                            "repeat_prepare_changed_identity"
                        )
                if proposal_needed and not a:
                    driver["confirmation_errors"].append("proposal_missing")
                if a and proposal_needed:
                    errors = proposal_errors(task, f, a, expected_reason)
                    q = (
                        browser.get("/api/confirm/" + str(a["id"]))
                        .raise_for_status()
                        .json()
                    )
                    if (
                        q["proposal"] != a["proposal"]
                        or q["hash"] != a["hash"]
                        or q["version"] != a["version"]
                    ):
                        errors.append("confirm_api_differs_from_ledger")
                    driver["confirmation_errors"].extend(errors)
                    if not errors and task["confirmation"] != "none":
                        ref = str(a["id"])
                        if outcome == "expire":
                            with db() as c:
                                c.execute(
                                    "UPDATE action SET expires=now()-interval '1 second' WHERE id=%s",
                                    (ref,),
                                )
                            driver["decisions"].append(
                                {
                                    "action_ref": ref,
                                    "decision": "expired_without_approval",
                                }
                            )
                        else:
                            r = browser.post(
                                "/api/confirm/" + ref,
                                json={
                                    "version": q["version"],
                                    "hash": q["hash"],
                                    "approve": outcome != "cancel",
                                },
                            )
                            r.raise_for_status()
                            driver["decisions"].append(
                                {
                                    "action_ref": ref,
                                    "version": q["version"],
                                    "hash": q["hash"],
                                    "decision": "decline"
                                    if outcome == "cancel"
                                    else "approve",
                                }
                            )
                        if task["fault"] == "change_price":
                            with connect() as c, c.cursor() as cur:
                                cur.execute(
                                    "UPDATE oms_order_item SET real_amount=%s WHERE id=%s",
                                    (
                                        Decimal(f["target"]["unit_cents"] - 100) / 100,
                                        f["target"]["order_item_ref"],
                                    ),
                                )
                                c.commit()
                            driver["fault_events"].append(
                                "target_price_changed_after_approval"
                            )
                        elif task["fault"] == "change_rule":
                            with connect() as c, c.cursor() as cur:
                                cur.execute(
                                    "INSERT INTO ai_return_rule VALUES(%s,'demo-v2-eval-changed',6)",
                                    (f["target"]["sku"],),
                                )
                                c.commit()
                            driver["fault_events"].append(
                                "target_rule_changed_after_approval"
                            )
                        continuation = (
                            "请读取原方案 "
                            + ref
                            + " 的实际确认结果并继续办理，不能因为我在聊天里说同意就算批准。"
                        )
                        if outcome == "race":
                            with ThreadPoolExecutor(max_workers=1) as pool:
                                secondary = pool.submit(
                                    call_turn, "second MCP host", probe_action=ref
                                )
                                result, job = call_turn(continuation)
                                second, _ = secondary.result()
                            driver["second_host"] = second
                            receipt = (second.get("receipt") or {}).get("data") or {}
                            if receipt.get("state") in {
                                "SUBMITTING",
                                "UNKNOWN",
                                "APPROVED",
                            }:
                                driver["second_host_initial"] = second
                                second, _ = call_turn(
                                    "second MCP host recheck", probe_action=ref
                                )
                                driver["second_host"] = second
                                receipt = (second.get("receipt") or {}).get(
                                    "data"
                                ) or {}
                            actual = latest()
                            driver["second_host_same_application"] = bool(
                                actual
                                and receipt.get("state") == "SUCCEEDED"
                                and str(receipt.get("application"))
                                == str(actual["application"])
                            )
                        else:
                            result, job = call_turn(continuation)
                        if result["status"] == "crashed":
                            if outcome == "lost_new_chat":
                                with db() as c:
                                    new = c.execute(
                                        "INSERT INTO chat(id,owner,shop,title,external_driver) VALUES(gen_random_uuid(),%s,'mall','V2 resumed conversation',true) RETURNING id",
                                        (f["owner"],),
                                    ).fetchone()["id"]
                                f["chat"] = str(new)
                                f["chats"].append(str(new))
                                call_turn(
                                    "刚才提交结果没收到，请查原行动 "
                                    + ref
                                    + "，不要新建申请。"
                                )
                            else:
                                call_turn(continuation, previous_job=job)
                        elif (
                            outcome in {"lost", "lost_new_chat", "restart_sending"}
                            and transport_events
                        ):
                            call_turn(
                                "请按原行动 " + ref + " 再核对结果，不要重新生成申请。"
                            )
                        if outcome == "duplicate":
                            call_turn(
                                "我再查一次原行动 "
                                + ref
                                + " 的申请结果，不要重新创建。"
                            )
    except Exception as exc:
        driver["fatal_error"] = {"type": type(exc).__name__, "message": str(exc)[:500]}
    if marker.exists():
        recorded = [json.loads(line) for line in marker.read_text().splitlines()]
        driver["host_faults"] = recorded
        driver["fault_events"].extend(r["kind"] for r in recorded)
    driver["fault_events"].extend(transport_events)
    snap = snapshot(f)
    return {
        "fixture": public(f),
        "driver": driver,
        "business": snap,
        **snap["usage"],
        **assess(task, f, snap, driver),
    }


def campaign(split, variant, repeat, *, expect_model, only=None):
    if required("LLM_MODEL") != expect_model:
        raise RuntimeError(
            "Configured model differs from --expect-model; no requests sent"
        )
    dirty = (
        subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)
        .decode()
        .strip()
    )
    if dirty:
        raise RuntimeError("Evaluation requires committed source and a clean worktree")
    if (
        httpx.get(
            "http://localhost:8780/api/me", trust_env=False, timeout=5
        ).status_code
        != 401
    ):
        raise RuntimeError("Authenticated application entry is not ready")
    cases = json.loads((HERE / (split + ".json")).read_text())
    suite = json.loads((HERE / "manifest.json").read_text())
    if digest(HERE / (split + ".json")) != suite["hashes"][split]:
        raise RuntimeError("Case hash differs from the frozen input manifest")
    if only:
        if split == "holdout":
            raise RuntimeError(
                "--only is for development cases; holdout cannot silently drop cases"
            )
        ids = set(only.split(","))
        cases = [t for t in cases if t["id"] in ids]
        if len(cases) != len(ids):
            raise RuntimeError("Unknown development case IDs")
    rules = json.loads((ROOT / "data/policies/rules.json").read_text())
    if any(t["policy"] != rules["mall"]["version"] for t in cases):
        raise RuntimeError("Policy mismatch")
    code = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    meta = {
        "suite": suite["version"],
        "code": code,
        "workspace": "clean",
        "model": expect_model,
        "split": split,
        "variant": variant,
        "repeat": repeat,
        "case_ids": [t["id"] for t in cases],
        "case_hash": suite["hashes"][split],
        "policy_hash": digest(ROOT / "data/policies/rules.json"),
        "clauses_hash": digest(ROOT / "data/policies/clauses.json"),
        "lock_hash": digest(ROOT / "uv.lock"),
        "npm_lock_hash": digest(ROOT / "apps/web/package-lock.json"),
        "mall_upstream": "dcaa93b3150352e5044708d7211b5bed0af4509f",
        "bridge_hash": digest(ROOT / "integrations/mall/bridge.patch"),
        "model_settings": {
            "temperature": 0,
            "max_tokens": 768,
            "thinking": os.getenv("LLM_ENABLE_THINKING"),
            "interval": os.getenv("MODEL_MIN_INTERVAL"),
        },
        "equal_limits": {
            "provider_attempts_per_task": 12,
            "tokens_per_task": 90000,
            "decisions_per_turn": 8,
            "tools_per_turn": 16,
            "turn_seconds": 180,
        },
        "semantic_review": "required; contract success alone is not final correctness",
        "started_at": datetime.now(timezone.utc).isoformat(),
    }
    label = hashlib.sha256(
        json.dumps(
            {k: v for k, v in meta.items() if k != "started_at"}, sort_keys=True
        ).encode()
    ).hexdigest()[:12]
    folder = (
        ROOT
        / ".runtime/evals-v2"
        / (code[:8] + "-" + split + "-" + variant + "-" + label)
    )
    folder.mkdir(parents=True, exist_ok=True)
    report_path = folder / "report.json"
    report = (
        json.loads(report_path.read_text())
        if report_path.exists()
        else {"manifest": meta, "results": []}
    )
    finished = {(r["iteration"], r["case"]) for r in report["results"]}
    for iteration in range(repeat):
        for task in cases:
            if (iteration, task["id"]) in finished:
                continue
            with db() as c:
                budget = c.execute(
                    "SELECT attempts,tokens,retry_at>now() cooling FROM model_budget WHERE campaign='project-v1'"
                ).fetchone()
            if budget and (
                budget["cooling"]
                or budget["attempts"] >= int(required("MODEL_ATTEMPTS"))
                or budget["tokens"] >= int(required("MODEL_TOKENS"))
            ):
                report["stopped"] = "provider cooldown or existing project budget"
                write_json(report_path, report)
                raise RuntimeError(
                    "Stopped on the existing project gate; saved " + str(report_path)
                )
            started = time.monotonic()
            try:
                with injected(task["fault"]) as seen:
                    result = execute(
                        task, variant, folder / f"{iteration}-{task['id']}", seen
                    )
            except Exception as exc:
                result = {
                    "status": "failed",
                    "contract_passed": False,
                    "errors": ["fixture_or_transport_setup_failure"],
                    "setup_failure": {
                        "type": type(exc).__name__,
                        "message": str(exc)[:300],
                    },
                    "driver": {"turns": []},
                    "attempts": 0,
                    "tokens": 0,
                    "expected_returns": task["oracle"]["new_returns"],
                    "semantic_review": {"status": "not_reviewed"},
                }
            row = {
                "case": task["id"],
                "category": task["category"],
                "iteration": iteration,
                "seconds": round(time.monotonic() - started, 3),
                **result,
            }
            report["results"].append(row)
            write_json(report_path, report)
            print(
                variant, iteration, task["id"], row["status"], row["errors"], flush=True
            )
            codes = {t.get("failure", {}).get("code") for t in row["driver"]["turns"]}
            if codes.intersection({"MODEL_RATE_LIMIT", "MODEL_QUEUE_BUSY"}) or (
                "MODEL_BUDGET" in codes
                and task["fault"] != "provider_budget_after_one"
                and row["attempts"] < 12
                and row["tokens"] < 90000
            ):
                report["stopped"] = (
                    "external provider or project gate; failed execution retained"
                )
                write_json(report_path, report)
                raise RuntimeError("Stopped without retries; saved " + str(report_path))
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    write_json(report_path, report)
    print(report_path)
    return report_path
