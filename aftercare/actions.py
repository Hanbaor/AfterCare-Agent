import hashlib
import json
import os
from datetime import datetime, timezone
from uuid import uuid4

import httpx
from psycopg.types.json import Jsonb

from .commerce import Shop
from . import service_cases
from .review import needs_review
from .contracts import BusinessError
from .db import db, emit, ticket
from .merchants import REVOKED_SUBMISSION, require_tool, return_store
from .policy import RULES, search, context as policy_context, validate_sources

UNRESOLVED = {"SUBMITTING", "UNKNOWN", "NEEDS_REVIEW"}


def public(r):
    return {
        **{k: r[k] for k in ("version", "hash", "proposal", "state", "application")},
        "created": r["created"].isoformat() if r.get("created") else None,
        "confirmed_at": r["approved_at"].isoformat() if r.get("approved_at") else None,
        "last_error": r.get("last_error"),
        "action_ref": str(r["id"]),
        "expires": r["expires"].isoformat(),
        "confirmation_url": os.getenv("PUBLIC_ORIGIN", "http://localhost:8780")
        + "/confirm/"
        + str(r["id"]),
    }


def owned(c, s, ref, lock=False):
    row = c.execute(
        "SELECT * FROM action WHERE id=%s AND owner=%s AND shop=%s AND member=%s"
        + (" FOR UPDATE" if lock else ""),
        (ref, s.owner, s.shop, s.member),
    ).fetchone()
    if not row:
        raise BusinessError("NOT_FOUND", "未找到本人方案")
    if row["state"] in ("WAITING_APPROVAL", "APPROVED") and row[
        "expires"
    ] <= datetime.now(timezone.utc):
        row["state"] = "EXPIRED"
        if lock:
            c.execute("UPDATE action SET state='EXPIRED' WHERE id=%s", (ref,))
    return row


def get(s, ref):
    with db() as c:
        return public(owned(c, s, ref))


def prepare(s, intent):
    item = intent.order_item_ref
    with db() as c:
        identity = (s.shop, s.member, item)
        c.execute("INSERT INTO guard VALUES(%s,%s,%s) ON CONFLICT DO NOTHING", identity)
        c.execute(
            "SELECT 1 FROM guard WHERE shop=%s AND member=%s AND item=%s FOR UPDATE",
            identity,
        )
        prior = c.execute(
            "SELECT * FROM action WHERE shop=%s AND member=%s AND item=%s ORDER BY version DESC LIMIT 1 FOR UPDATE",
            identity,
        ).fetchone()
        if prior and prior["state"] in UNRESOLVED:
            return public(prior)
        q = Shop(s).quote(item)
        if needs_review(intent.reason):
            review = service_cases.create(
                s,
                "RETURN_REVIEW",
                intent.reason,
                item,
                facts={"product": q.model_dump(mode="json")},
                c=c,
            )
            return service_cases.review_result(review, c)
        hold = service_cases.review_hold(c, s, item)
        if hold:
            return service_cases.review_result(hold, c)
        if not q.eligible:
            raise BusinessError(
                q.decision, "当前明细无法申请：" + q.decision, "查询已有售后或联系人工"
            )
        if q.rule_version != RULES[s.shop]["version"]:
            raise BusinessError("PROPOSAL_STALE", "商城与政策版本不一致")
        evidence = search(
            s.shop,
            "整项退货 申请窗口 参考金额",
            **policy_context(s.shop, q),
            include_required=True,
        )
        p = {**q.model_dump(mode="json"), **intent.model_dump(), "sources": evidence}
        h = hashlib.sha256(
            json.dumps(p, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        version = 1
        if prior:
            version = prior["version"] + 1
            if prior["state"] in ("WAITING_APPROVAL", "APPROVED"):
                replaces_agent_draft = (
                    not s.agent and prior["initiated_by_agent"] and prior["state"] == "WAITING_APPROVAL"
                )
                if (
                    not replaces_agent_draft
                    and prior["hash"] == h
                    and prior["expires"] > datetime.now(timezone.utc)
                ):
                    return public(prior)
                c.execute(
                    "UPDATE action SET state='SUPERSEDED' WHERE id=%s", (prior["id"],)
                )
        ref = uuid4()
        store_id = return_store(s, item, c)
        r = c.execute(
            """INSERT INTO action(id,owner,shop,member,item,version,hash,proposal,
                                  initiated_by_agent,merchant_store_id,state,expires)
          VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'WAITING_APPROVAL',now()+interval '15 minutes') RETURNING *""",
            (ref, s.owner, s.shop, s.member, item, version, h, Jsonb(p), s.agent, store_id),
        ).fetchone()
        emit(c, s, "proposal", {"action_ref": str(ref), "version": version})
        return public(r)


def decide(s, ref, version, h, approve):
    with db() as c:
        r = owned(c, s, ref, True)
        if r["hash"] != h or r["version"] != version:
            raise BusinessError("PROPOSAL_STALE", "方案已经更新")
        if r["state"] != "WAITING_APPROVAL":
            if r["state"] == "REJECTED" and (r.get("last_error") or {}).get("code") == "MERCHANT_PERMISSION_DENIED":
                return public(r)
            if r["state"] in ("APPROVED", "SUCCEEDED", "CANCELLED"):
                return public(r)
            raise BusinessError(r["state"], "方案当前无法确认")
        if approve and r["initiated_by_agent"]:
            if rejected := reject_if_submit_permission_revoked(c, s, r):
                return rejected
        state = "APPROVED" if approve else "CANCELLED"
        c.execute(
            "UPDATE action SET state=%s,approved_by=%s,approved_at=now(),approved_hash=%s,approved_version=%s WHERE id=%s",
            (
                state,
                s.owner if approve else None,
                h if approve else None,
                version if approve else None,
                ref,
            ),
        )
        emit(c, s, "decision", {"action_ref": str(ref), "state": state})
        if approve:
            chat = c.execute(
                """SELECT chat FROM event WHERE owner=%s AND shop=%s AND kind='tool'
                AND body->>'name'='prepare_return_application' AND body->'result'->'data'->>'action_ref'=%s
                AND chat IN (SELECT id FROM chat WHERE NOT external_driver) ORDER BY id DESC LIMIT 1""",
                (s.owner, s.shop, str(ref)),
            ).fetchone()
            if chat:
                c.execute(
                    "INSERT INTO job(id,chat,input,customer_intent) VALUES(gen_random_uuid(),%s,%s,%s)",
                    (
                        chat["chat"],
                        "网页已批准原方案 " + str(ref) + "。请提交原行动，回查申请。",
                        Jsonb({"kind": "approved_return_resume", "action_ref": str(ref)}),
                    ),
                )
        return public(owned(c, s, ref))


def reject_if_submit_permission_revoked(c, s, row):
    try:
        require_tool(s, "commit_return_application", {"order_item_ref": row["item"]}, c)
    except BusinessError as exc:
        if exc.code != "MERCHANT_PERMISSION_DENIED":
            raise
        rejected = c.execute(
            """UPDATE action SET state='REJECTED',last_error=%s,lease=NULL
               WHERE id=%s RETURNING *""",
            (Jsonb(REVOKED_SUBMISSION), row["id"]),
        ).fetchone()
        emit(c, s, "action", {"action_ref": str(row["id"]), "state": "REJECTED", "application": None})
        return public(rejected)
    return None


def commit(s, ref):
    with db() as c:
        hint = owned(c, s, ref)
        c.execute(
            "SELECT 1 FROM guard WHERE shop=%s AND member=%s AND item=%s FOR UPDATE",
            (s.shop, s.member, hint["item"]),
        )
        r = owned(c, s, ref, True)
        previous = r["state"]
        if previous in ("SUCCEEDED", "NEEDS_REVIEW", "REJECTED"):
            return public(r)
        if (
            previous == "SUBMITTING"
            and r["lease"]
            and r["lease"] > datetime.now(timezone.utc)
        ):
            return public(r)
        if previous not in {"APPROVED", "SUBMITTING", "UNKNOWN"}:
            raise BusinessError(
                {
                    "WAITING_APPROVAL": "APPROVAL_REQUIRED",
                    "EXPIRED": "APPROVAL_EXPIRED",
                }.get(previous, "PROPOSAL_STALE"),
                "请核对并确认当前有效方案",
            )
        if (r["approved_by"], r["approved_hash"], r["approved_version"]) != (
            s.owner,
            r["hash"],
            r["version"],
        ):
            raise BusinessError("APPROVAL_REQUIRED", "批准记录与方案不一致")
        if previous == "APPROVED" and service_cases.review_hold(c, s, r["item"]):
            raise BusinessError("REVIEW_REQUIRED", "该商品需要人工核查，请查看服务记录")
        requires_grant = s.agent or r["initiated_by_agent"]
        grant_target = {"order_item_ref": r["item"]}
        if previous == "APPROVED" and requires_grant:
            if rejected := reject_if_submit_permission_revoked(c, s, r):
                return rejected
        c.execute(
            "UPDATE action SET state='SUBMITTING',lease=now()+interval '30 seconds',attempts=attempts+1 WHERE id=%s",
            (ref,),
        )
    shop = Shop(s)
    application = None
    failure = None
    try:
        if previous in UNRESOLVED:
            try:
                application = shop.operation(ref)
            except BusinessError as exc:
                if exc.code != "NOT_FOUND":
                    raise
        if application is None:
            # A missing operation can be an in-flight transaction. Revalidate before any
            # new send, retain UNKNOWN on disagreement, and keep checking the original key.
            validate_sources(s.shop, r["proposal"], shop.quote(r["item"]))
            if requires_grant:
                with db() as c:
                    require_tool(s, "commit_return_application", grant_target, c)
                    application = shop.submit(r)
            else:
                application = shop.submit(r)
        proof = shop.application(application)
        if (
            str(proof["order_item_ref"]) != r["item"]
            or str(proof["application_ref"]) != application
        ):
            raise ValueError("商城回查不匹配")
        state = "SUCCEEDED"
    except BusinessError as exc:
        failure = {"code": exc.code, "message": str(exc), "next_step": exc.next_step}
        state = (
            "REJECTED"
            if previous == "APPROVED"
            and application is None
            and exc.code not in ("PAYLOAD_CONFLICT", "NOT_FOUND")
            else "UNKNOWN"
        )
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        state = "UNKNOWN"
        failure = {
            "code": "SUBMISSION_UNKNOWN",
            "message": "暂时没有取得可核对的提交结果",
            "next_step": "继续核对原操作，不要重新申请",
        }
    with db() as c:
        current = owned(c, s, ref, True)
        if current["state"] == "SUCCEEDED":
            return public(current)
        if state == "UNKNOWN" and current["attempts"] >= 3:
            state = "NEEDS_REVIEW"
            ticket(
                c,
                s,
                "商城提交结果需要人工核对",
                {"action_ref": str(ref), "item": r["item"]},
            )
        c.execute(
            "UPDATE action SET state=%s,application=%s,last_error=%s,lease=now()+interval '5 seconds' WHERE id=%s",
            (
                state,
                application if state == "SUCCEEDED" else None,
                Jsonb(failure) if failure else None,
                ref,
            ),
        )
        emit(
            c,
            s,
            "action",
            {
                "action_ref": str(ref),
                "state": state,
                "application": application if state == "SUCCEEDED" else None,
            },
        )
        return public(owned(c, s, ref))


def cancel(s, ref):
    with db() as c:
        hint = owned(c, s, ref)
        c.execute(
            "SELECT 1 FROM guard WHERE shop=%s AND member=%s AND item=%s FOR UPDATE",
            (s.shop, s.member, hint["item"]),
        )
        row = owned(c, s, ref, True)
        if row["state"] in ("WAITING_APPROVAL", "APPROVED"):
            c.execute("UPDATE action SET state='CANCELLED' WHERE id=%s", (ref,))
            emit(
                c,
                s,
                "decision",
                {
                    "action_ref": str(ref),
                    "state": "CANCELLED",
                    "source": "customer_cancellation",
                },
            )
        return public(owned(c, s, ref))
