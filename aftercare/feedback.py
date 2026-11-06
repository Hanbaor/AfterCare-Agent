"""Only customers can rate their own assistant messages; Agent tools cannot self-rate."""

from .db import db
from .contracts import BusinessError


def save(s, event_id, rating, comment):
    with db() as c:
        event = c.execute(
            "SELECT id FROM event WHERE id=%s AND owner=%s AND shop=%s AND kind='assistant'",
            (event_id, s.owner, s.shop),
        ).fetchone()
        if not event:
            raise BusinessError("NOT_FOUND", "未找到本人的客服回复")
        c.execute(
            """INSERT INTO chat_feedback(event_id,owner,shop,rating,comment) VALUES(%s,%s,%s,%s,%s)
            ON CONFLICT(event_id) DO UPDATE SET rating=excluded.rating,comment=excluded.comment,updated=now()""",
            (event_id, s.owner, s.shop, rating, comment),
        )
    return {"event_id": event_id, "rating": rating, "comment": comment}


def listing(s, chat):
    with db() as c:
        if not c.execute(
            "SELECT id FROM chat WHERE id=%s AND owner=%s AND shop=%s",
            (chat, s.owner, s.shop),
        ).fetchone():
            raise BusinessError("NOT_FOUND", "未找到本人会话")
        return c.execute(
            """SELECT f.event_id,f.rating,f.comment FROM chat_feedback f JOIN event e ON e.id=f.event_id
            WHERE e.chat=%s AND f.owner=%s AND f.shop=%s ORDER BY f.updated DESC""",
            (chat, s.owner, s.shop),
        ).fetchall()


def quality():
    with db() as c:
        summary = c.execute(
            "SELECT count(*) total,count(*) FILTER (WHERE rating=-1) unresolved FROM chat_feedback"
        ).fetchone()
        rows = c.execute("""SELECT f.event_id,f.rating,f.comment,f.updated,f.owner,f.shop,e.chat,e.body->>'message' answer,
            (SELECT body->>'message' FROM event u WHERE u.chat=e.chat AND u.kind='user' AND u.id<e.id ORDER BY u.id DESC LIMIT 1) question
            FROM chat_feedback f JOIN event e ON e.id=f.event_id ORDER BY f.updated DESC LIMIT 50""").fetchall()
    return {
        "summary": summary,
        "items": rows,
        "scope": "当前累计反馈和最近 50 条明细，包含演示/测试账号；非真实顾客满意度或模型正确率",
    }
