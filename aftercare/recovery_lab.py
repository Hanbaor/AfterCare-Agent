"""Safe, isolated fault-injection and recovery lab for live operator demonstrations.

Every scenario operates strictly on newly created synthetic ``QA`` fixture orders
owned by ``demo6`` so seeded ``AC`` demo records are never mutated and zero LLM
API calls are issued.
"""

import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from psycopg.types.json import Jsonb

from . import actions
from .commerce import Shop
from .contracts import BusinessError, Intent
from .dataset import connect
from .db import db, scope
from .doctor import active
from .reference import store


def _create_qa_order(shop):
    """Create an isolated synthetic QA order outside the seeded AC namespace."""
    n = 10**10 + uuid4().int % 10**12
    sn = f"QA{n}"
    if shop == "reference":
        with store() as c:
            c.execute(
                "INSERT INTO purchase VALUES(?,?,'2026-11-03 04:00:00','received')",
                (sn, "client-6"),
            )
            c.execute(
                "INSERT INTO line VALUES(?,?,?,?,3,4900)",
                (f"L-{n}", sn, "演练耳机", "LAB-BLUE"),
            )
        return sn, f"L-{n}"
    with connect() as c, c.cursor() as cur:
        cur.execute(
            """INSERT INTO oms_order(id,order_sn,member_id,status,confirm_status,receive_time,delete_status,receiver_name,receiver_phone,create_time)
            VALUES(%s,%s,81006,3,1,'2026-11-03 04:00:00',0,'QA-LAB','00000000000','2026-11-03 04:00:00')""",
            (n, sn),
        )
        cur.execute(
            "INSERT INTO oms_order_item(id,order_id,order_sn,product_id,product_name,product_sku_code,product_quantity,product_price,real_amount) "
            "VALUES(%s,%s,%s,83000,'演练耳机','LAB-BLUE',3,50,49)",
            (n, n, sn),
        )
        c.commit()
    return str(n), str(n)


def _merchant_row_count(shop, order_ref):
    if shop == "reference":
        with store() as c:
            row = c.execute(
                "SELECT count(*) FROM claim c JOIN line l ON l.code=c.code WHERE l.receipt=?",
                (order_ref,),
            ).fetchone()
            return int(row[0])
    with connect() as c, c.cursor() as cur:
        cur.execute(
            "SELECT count(*) FROM oms_order_return_apply WHERE order_id=%s",
            (order_ref,),
        )
        return int(cur.fetchone()[0])


def _step(steps, *, title, layer, status, pg_state, merchant_state, detail, started):
    steps.append(
        {
            "step": len(steps) + 1,
            "title": title,
            "layer": layer,
            "status": status,
            "pg_state": pg_state,
            "merchant_state": merchant_state,
            "detail": detail,
            "ms": round((time.monotonic() - started) * 1000, 1),
        }
    )


SCENARIOS = ("receipt-loss", "tamper-guard", "concurrent-idempotency")


def run_scenario(scenario: str):
    """Execute one deterministic fault-recovery scenario against live PostgreSQL + merchant DB."""
    if scenario not in SCENARIOS:
        raise BusinessError("UNKNOWN_SCENARIO", f"不支持的演练场景：{scenario}")
    shop = active()
    s = scope("demo6", shop)
    steps = []
    overall_start = time.monotonic()

    if scenario == "receipt-loss":
        t0 = time.monotonic()
        order_ref, item_ref = _create_qa_order(shop)
        _step(
            steps,
            title="创建隔离合成 QA 订单",
            layer="merchant",
            status="ok",
            pg_state="—",
            merchant_state="订单已签收 · 0 条售后",
            detail=f"order_ref={order_ref} · item_ref={item_ref}（不影响演示数据）",
            started=t0,
        )

        t1 = time.monotonic()
        draft = actions.prepare(
            s,
            Intent(
                order_item_ref=item_ref,
                reason_code="QUALITY",
                reason="演练：右耳无声，验证回执丢失自动恢复",
            ),
        )
        _step(
            steps,
            title="生成退货方案草稿（v1 + 内容指纹）",
            layer="postgres",
            status="ok",
            pg_state=draft["state"],
            merchant_state="0 条售后",
            detail=f"action_ref={draft['action_ref'][:8]} · hash={draft['hash'][:12]}",
            started=t1,
        )

        t2 = time.monotonic()
        approved = actions.decide(
            s, draft["action_ref"], draft["version"], draft["hash"], True
        )
        _step(
            steps,
            title="记录本人可信确认（绑定版本与哈希）",
            layer="postgres",
            status="ok",
            pg_state=approved["state"],
            merchant_state="0 条售后",
            detail=f"approved_version=v{approved['version']} · hash={approved['hash'][:12]}",
            started=t2,
        )

        t3 = time.monotonic()
        with db() as c:
            row = actions.owned(c, s, draft["action_ref"], True)
            c.execute(
                "UPDATE action SET state='SUBMITTING', lease=now()+interval '30 seconds', attempts=attempts+1 WHERE id=%s",
                (draft["action_ref"],),
            )
        dropped_receipt = Shop(s).submit(row)
        with db() as c:
            c.execute(
                "UPDATE action SET state='UNKNOWN', application=NULL, lease=now()-interval '1 second', "
                "last_error=%s WHERE id=%s",
                (
                    Jsonb(
                        {
                            "code": "SUBMISSION_UNKNOWN",
                            "message": "故障注入：商城已提交事务，协调端丢弃 HTTP 回执",
                        }
                    ),
                    draft["action_ref"],
                ),
            )
        _step(
            steps,
            title="故障注入：商城事务已落库，协调端丢弃 HTTP 回执",
            layer="fault",
            status="fault",
            pg_state="UNKNOWN",
            merchant_state=f"已写入申请 {dropped_receipt}（1 条）",
            detail=f"商城真实申请编号 {dropped_receipt} 已落库，但 PostgreSQL 账本停留在 UNKNOWN",
            started=t3,
        )

        t4 = time.monotonic()
        recovered = actions.commit(s, draft["action_ref"])
        rows = _merchant_row_count(shop, order_ref)
        _step(
            steps,
            title="按原 operation_id 核对商城并恢复账本",
            layer="mcp",
            status="ok" if recovered["state"] == "SUCCEEDED" and rows == 1 else "error",
            pg_state=recovered["state"],
            merchant_state=f"回查命中申请 {recovered['application']}（共 {rows} 条）",
            detail=f"原回执 {dropped_receipt} == 恢复回执 {recovered['application']} · 零重复写入",
            started=t4,
        )
        return {
            "scenario": scenario,
            "title": "Java 事务已提交但 HTTP 回执丢失 → 对账恢复",
            "shop": shop,
            "passed": recovered["state"] == "SUCCEEDED"
            and recovered["application"] == dropped_receipt
            and rows == 1,
            "elapsed_ms": round((time.monotonic() - overall_start) * 1000, 1),
            "summary": {
                "order_ref": order_ref,
                "action_ref": draft["action_ref"],
                "dropped_receipt": dropped_receipt,
                "recovered_receipt": recovered["application"],
                "merchant_rows": rows,
            },
            "steps": steps,
        }

    if scenario == "tamper-guard":
        t0 = time.monotonic()
        order_ref, item_ref = _create_qa_order(shop)
        v1 = actions.prepare(
            s,
            Intent(
                order_item_ref=item_ref,
                reason_code="QUALITY",
                reason="演练 v1：初次原因",
            ),
        )
        _step(
            steps,
            title="生成初始方案 v1",
            layer="postgres",
            status="ok",
            pg_state="WAITING_APPROVAL (v1)",
            merchant_state="0 条售后",
            detail=f"v1 hash={v1['hash'][:12]}",
            started=t0,
        )

        t1 = time.monotonic()
        v2 = actions.prepare(
            s,
            Intent(
                order_item_ref=item_ref,
                reason_code="QUALITY",
                reason="演练 v2：更新原因触发旧版失效",
            ),
        )
        _step(
            steps,
            title="内容变更生成 v2，自动作废 v1（SUPERSEDED）",
            layer="postgres",
            status="ok",
            pg_state="v1=SUPERSEDED · v2=WAITING_APPROVAL",
            merchant_state="0 条售后",
            detail=f"v2 hash={v2['hash'][:12]}（与 v1 指纹不同）",
            started=t1,
        )

        t2 = time.monotonic()
        tamper_code = None
        try:
            actions.decide(s, v2["action_ref"], v2["version"], v1["hash"], True)
        except BusinessError as exc:
            tamper_code = exc.code
        _step(
            steps,
            title="拦截攻击：使用旧版 v1 指纹尝试批准 v2",
            layer="fault",
            status="ok" if tamper_code == "PROPOSAL_STALE" else "error",
            pg_state="WAITING_APPROVAL（未被批准）",
            merchant_state="0 条售后",
            detail=f"后端哈希比对拒绝：{tamper_code}",
            started=t2,
        )

        t3 = time.monotonic()
        unapproved_code = None
        try:
            actions.commit(s, v2["action_ref"])
        except BusinessError as exc:
            unapproved_code = exc.code
        rows = _merchant_row_count(shop, order_ref)
        _step(
            steps,
            title="拦截越权：未批准直接调用 commit 提交商城",
            layer="mcp",
            status="ok"
            if unapproved_code == "APPROVAL_REQUIRED" and rows == 0
            else "error",
            pg_state="WAITING_APPROVAL",
            merchant_state=f"{rows} 条售后（零误写）",
            detail=f"执行层拒绝未授权写入：{unapproved_code}",
            started=t3,
        )
        return {
            "scenario": scenario,
            "title": "内容指纹防篡改 & 未批准越权写入拦截",
            "shop": shop,
            "passed": tamper_code == "PROPOSAL_STALE"
            and unapproved_code == "APPROVAL_REQUIRED"
            and rows == 0,
            "elapsed_ms": round((time.monotonic() - overall_start) * 1000, 1),
            "summary": {
                "order_ref": order_ref,
                "v1_hash": v1["hash"][:12],
                "v2_hash": v2["hash"][:12],
                "tamper_error": tamper_code,
                "commit_error": unapproved_code,
                "merchant_rows": rows,
            },
            "steps": steps,
        }

    if scenario == "concurrent-idempotency":
        t0 = time.monotonic()
        order_ref, item_ref = _create_qa_order(shop)
        draft = actions.prepare(
            s,
            Intent(
                order_item_ref=item_ref,
                reason_code="QUALITY",
                reason="演练：双并发提交幂等保护",
            ),
        )
        actions.decide(s, draft["action_ref"], draft["version"], draft["hash"], True)
        _step(
            steps,
            title="准备并批准 QA 退货方案",
            layer="postgres",
            status="ok",
            pg_state="APPROVED",
            merchant_state="0 条售后",
            detail=f"action_ref={draft['action_ref'][:8]} · order_ref={order_ref}",
            started=t0,
        )

        t1 = time.monotonic()
        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(actions.commit, s, draft["action_ref"])
            f2 = pool.submit(actions.commit, s, draft["action_ref"])
            r1, r2 = f1.result(), f2.result()
        final = actions.get(s, draft["action_ref"])
        rows = _merchant_row_count(shop, order_ref)
        _step(
            steps,
            title="并发发起 2 次 commit（guard 行锁 + 30s 租约）",
            layer="mcp",
            status="ok" if final["state"] == "SUCCEEDED" and rows == 1 else "error",
            pg_state=final["state"],
            merchant_state=f"共 {rows} 条申请 · 编号 {final['application']}",
            detail=f"线程1={r1['state']}({r1.get('application')}) · 线程2={r2['state']}({r2.get('application')})",
            started=t1,
        )
        return {
            "scenario": scenario,
            "title": "双并发提交幂等锁（guard + 租约）验证",
            "shop": shop,
            "passed": final["state"] == "SUCCEEDED" and rows == 1,
            "elapsed_ms": round((time.monotonic() - overall_start) * 1000, 1),
            "summary": {
                "order_ref": order_ref,
                "action_ref": draft["action_ref"],
                "thread_1_state": r1["state"],
                "thread_2_state": r2["state"],
                "final_receipt": final["application"],
                "merchant_rows": rows,
            },
            "steps": steps,
        }

    raise BusinessError("UNKNOWN_SCENARIO", f"不支持的演练场景：{scenario}")


if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) != 2:
        raise SystemExit(2)
    print(json.dumps(run_scenario(sys.argv[1]), ensure_ascii=False))
