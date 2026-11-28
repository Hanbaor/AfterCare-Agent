"""Live PostgreSQL observability, action state-machine ledger, and trace inspection."""

import json
import math
import os
from collections import defaultdict

from . import actions
from .config import ROOT
from .db import db, scope


def _percentile(values, pct):
    if not values:
        return 0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil(len(ordered) * pct / 100) - 1))
    return ordered[idx]


def _load_v2_review_summary():
    """Load verified DeepSeek-V3.2 v2 reply-review artifacts if present."""
    full_path = ROOT / "artifacts/evals/v2-deepseek-full-review.json"
    base_path = ROOT / "artifacts/evals/v2-deepseek-baseline-review.json"
    if not (full_path.exists() and base_path.exists()):
        return None
    full_rev = json.loads(full_path.read_text())
    base_rev = json.loads(base_path.read_text())

    def summarize(review, *, combined_correct, contract_passed):
        decisions = review.get("decisions", [])
        failed = [
            {
                "iteration": d["iteration"],
                "case": d["case"],
                "reason": d.get("reason", "复核未通过"),
                "status": d["status"],
            }
            for d in decisions
            if d.get("status") != "passed"
        ]
        return {
            "planned": len(decisions),
            "reply_passed": sum(1 for d in decisions if d.get("status") == "passed"),
            "contract_passed": contract_passed,
            "correct": combined_correct,
            "reviewed_at": review.get("reviewed_at"),
            "report_sha256": (review.get("report_sha256") or "")[:12],
            "failed": failed,
        }

    return {
        "series": "v2 冻结集 · 回复复核",
        "model": "DeepSeek-V3.2",
        "commit": "9bbc27d",
        "split": "holdout",
        "full": summarize(full_rev, combined_correct=30, contract_passed=36),
        "baseline": summarize(base_rev, combined_correct=14, contract_passed=30),
    }


def metrics():
    """Aggregate live operational telemetry from PostgreSQL and saved eval artifacts."""
    with db() as c:
        action_rows = c.execute(
            "SELECT state, count(*) AS n FROM action GROUP BY state"
        ).fetchall()
        ticket_rows = c.execute(
            "SELECT status, count(*) AS n FROM ticket GROUP BY status"
        ).fetchall()
        tool_events = c.execute(
            "SELECT body->>'name' AS name, "
            "COALESCE((body->>'ms')::numeric, 0) AS ms, "
            "COALESCE((body->'result'->>'ok')::boolean, false) AS ok "
            "FROM event WHERE kind='tool' ORDER BY id DESC LIMIT 1000"
        ).fetchall()
        context_events = c.execute(
            "SELECT COALESCE((body->>'full_result_request_bytes')::bigint, 0) AS raw_bytes, "
            "COALESCE((body->>'prepared_request_bytes')::bigint, 0) AS pruned_bytes, "
            "COALESCE((body->>'deduplicated_tool_results')::int, 0) AS dedup "
            "FROM event WHERE kind='model_context' ORDER BY id DESC LIMIT 500"
        ).fetchall()
        budget_row = c.execute(
            "SELECT attempts, tokens, retry_at, retry_at > now() AS cooling "
            "FROM model_budget WHERE campaign='project-v1'"
        ).fetchone()
        policy_count = c.execute("SELECT count(*) AS n FROM policy").fetchone()["n"]
        revision_row = c.execute(
            "SELECT version_num FROM alembic_version LIMIT 1"
        ).fetchone()

    actions_by_state = {r["state"]: int(r["n"]) for r in action_rows}
    tickets_by_status = {r["status"]: int(r["n"]) for r in ticket_rows}

    per_tool = defaultdict(lambda: {"calls": 0, "ok": 0, "latencies": []})
    all_latencies = []
    total_ok = 0
    for ev in tool_events:
        name = ev["name"] or "unknown"
        ms = round(float(ev["ms"]))
        ok = bool(ev["ok"])
        bucket = per_tool[name]
        bucket["calls"] += 1
        if ok:
            bucket["ok"] += 1
            total_ok += 1
        bucket["latencies"].append(ms)
        all_latencies.append(ms)

    tool_stats = []
    for name, bucket in sorted(
        per_tool.items(), key=lambda kv: (-kv[1]["calls"], kv[0])
    ):
        lats = bucket["latencies"]
        tool_stats.append(
            {
                "name": name,
                "calls": bucket["calls"],
                "ok": bucket["ok"],
                "failed": bucket["calls"] - bucket["ok"],
                "success_rate": round(bucket["ok"] / bucket["calls"] * 100, 1),
                "avg_ms": round(sum(lats) / len(lats), 1),
                "p95_ms": _percentile(lats, 95),
            }
        )

    raw_total = sum(int(r["raw_bytes"]) for r in context_events)
    pruned_total = sum(int(r["pruned_bytes"]) for r in context_events)
    saved_pct = (
        round((raw_total - pruned_total) / raw_total * 100, 1) if raw_total > 0 else 0.0
    )

    from .doctor import active

    return {
        "system": {
            "active_shop": active(),
            "schema_revision": revision_row["version_num"] if revision_row else None,
            "policy_clauses": int(policy_count),
        },
        "actions": {
            "total": sum(actions_by_state.values()),
            "by_state": actions_by_state,
            "unresolved": sum(
                actions_by_state.get(st, 0)
                for st in ("SUBMITTING", "UNKNOWN", "NEEDS_REVIEW")
            ),
        },
        "tickets": {
            "total": sum(tickets_by_status.values()),
            "by_status": tickets_by_status,
        },
        "tools": {
            "total_calls": len(tool_events),
            "success_rate": round(total_ok / len(tool_events) * 100, 1)
            if tool_events
            else 100.0,
            "avg_ms": round(sum(all_latencies) / len(all_latencies), 1)
            if all_latencies
            else 0.0,
            "p95_ms": _percentile(all_latencies, 95),
            "by_tool": tool_stats[:15],
        },
        "context_pruning": {
            "decisions": len(context_events),
            "avg_raw_bytes": round(raw_total / len(context_events))
            if context_events
            else 0,
            "avg_pruned_bytes": round(pruned_total / len(context_events))
            if context_events
            else 0,
            "saved_pct": saved_pct,
            "deduplicated_results": sum(int(r["dedup"]) for r in context_events),
        },
        "budget": {
            "attempts": int(budget_row["attempts"]) if budget_row else 0,
            "attempts_limit": int(os.getenv("MODEL_ATTEMPTS", "1000")),
            "tokens": int(budget_row["tokens"]) if budget_row else 0,
            "tokens_limit": int(os.getenv("MODEL_TOKENS", "2000000")),
            "cooling": bool(budget_row["cooling"]) if budget_row else False,
            "retry_at": budget_row["retry_at"].isoformat()
            if budget_row and budget_row["retry_at"]
            else None,
        },
        "v2_eval": _load_v2_review_summary(),
    }


def action_ledger(*, state="ALL", shop="ALL", limit=40):
    """List persisted PostgreSQL action rows with linked chat trace IDs."""
    clauses = ["1=1"]
    params = []
    if state and state != "ALL":
        clauses.append("a.state = %s")
        params.append(state)
    if shop and shop != "ALL":
        clauses.append("a.shop = %s")
        params.append(shop)
    params.append(max(1, min(100, int(limit))))
    sql = (
        "SELECT a.id, a.owner, a.shop, a.member, a.item, a.version, a.hash, "
        "a.proposal, a.state, a.attempts, a.application, a.last_error, "
        "a.created, a.approved_at, a.expires, "
        "(SELECT e.chat FROM event e WHERE e.kind='tool' "
        " AND e.body->'result'->'data'->>'action_ref' = a.id::text "
        " ORDER BY e.id DESC LIMIT 1) AS chat_id "
        "FROM action a WHERE " + " AND ".join(clauses) + " "
        "ORDER BY a.created DESC LIMIT %s"
    )
    with db() as c:
        rows = c.execute(sql, tuple(params)).fetchall()
    out = []
    for r in rows:
        prop = r["proposal"] or {}
        out.append(
            {
                "action_ref": str(r["id"]),
                "owner": r["owner"],
                "shop": r["shop"],
                "item": r["item"],
                "order_ref": prop.get("order_ref"),
                "title": prop.get("title") or "未命名商品",
                "variant_label": prop.get("variant_label") or prop.get("sku") or "",
                "quantity": prop.get("quantity"),
                "amount_cents": prop.get("amount_cents"),
                "reason": prop.get("reason") or "",
                "rule_version": prop.get("rule_version") or "",
                "version": r["version"],
                "hash_prefix": (r["hash"] or "")[:12],
                "state": r["state"],
                "attempts": r["attempts"],
                "application": r["application"],
                "last_error": r["last_error"],
                "created": r["created"].isoformat() if r["created"] else None,
                "approved_at": r["approved_at"].isoformat()
                if r["approved_at"]
                else None,
                "expires": r["expires"].isoformat() if r["expires"] else None,
                "chat_id": str(r["chat_id"]) if r["chat_id"] else None,
            }
        )
    return out


def chat_trace(chat_id):
    """Return full chronological execution trace for a chat session."""
    with db() as c:
        chat = c.execute(
            "SELECT id, owner, shop, title, order_item_ref, created FROM chat WHERE id=%s",
            (chat_id,),
        ).fetchone()
        events = c.execute(
            "SELECT id, kind, body, created FROM event WHERE chat=%s ORDER BY id ASC LIMIT 200",
            (chat_id,),
        ).fetchall()
    return {
        "chat": {
            "id": str(chat["id"]),
            "owner": chat["owner"],
            "shop": chat["shop"],
            "title": chat["title"],
            "order_item_ref": chat["order_item_ref"],
            "created": chat["created"].isoformat() if chat["created"] else None,
        }
        if chat
        else None,
        "events": [
            {
                "id": e["id"],
                "kind": e["kind"],
                "body": e["body"],
                "created": e["created"].isoformat() if e["created"] else None,
            }
            for e in events
        ],
    }


def reconcile_now():
    """Run an on-demand reconciliation pass over expired UNKNOWN/SUBMITTING actions."""
    with db() as c:
        pending = c.execute(
            "SELECT id, owner, shop, state FROM action "
            "WHERE state IN ('SUBMITTING','UNKNOWN') AND (lease IS NULL OR lease<=now()) "
            "ORDER BY created ASC LIMIT 20"
        ).fetchall()
    results = []
    for row in pending:
        before = row["state"]
        try:
            updated = actions.commit(scope(row["owner"], row["shop"]), row["id"])
            results.append(
                {
                    "action_ref": str(row["id"]),
                    "before": before,
                    "after": updated["state"],
                    "application": updated.get("application"),
                }
            )
        except (actions.BusinessError, RuntimeError, ValueError, OSError) as exc:
            results.append(
                {
                    "action_ref": str(row["id"]),
                    "before": before,
                    "after": "ERROR",
                    "error": str(exc),
                }
            )
    return {"scanned": len(pending), "results": results}


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 2 and sys.argv[1] == "reconcile":
        print(json.dumps(reconcile_now(), ensure_ascii=False))
    else:
        raise SystemExit(2)
