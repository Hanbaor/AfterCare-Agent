import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from . import actions, agent
from .config import dsn
from .db import db, emit, scope


def pending():
    with db() as c:
        return c.execute("""SELECT id,owner,shop FROM action WHERE state IN ('SUBMITTING','UNKNOWN')
        AND lease<=now() ORDER BY lease LIMIT 1""").fetchone()


def take_job():
    with db() as c:
        return c.execute("""WITH next AS (SELECT j.id FROM job j WHERE (j.state='READY' OR (j.state='RUNNING' AND j.lease<now()))
            AND NOT EXISTS(SELECT 1 FROM job earlier WHERE earlier.chat=j.chat AND earlier.created<j.created AND earlier.state IN ('RUNNING','READY'))
            ORDER BY j.created FOR UPDATE SKIP LOCKED LIMIT 1)
            UPDATE job SET state='RUNNING',lease=now()+interval '4 minutes' FROM next,chat WHERE job.id=next.id AND chat.id=job.chat
            RETURNING job.*,chat.owner,chat.shop""").fetchone()


async def loop():
    while True:
        try:
            row = await asyncio.to_thread(pending)
            if row:
                await asyncio.to_thread(
                    actions.commit, scope(row["owner"], row["shop"]), row["id"]
                )
            j = await asyncio.to_thread(take_job)
            if j:
                s = scope(j["owner"], j["shop"])
                try:
                    reply = await agent.run(j)
                    status = "DONE"
                except Exception as exc:
                    status = "FAILED"
                    reply = (
                        str(exc)
                        if isinstance(exc, (RuntimeError, ValueError))
                        and len(str(exc)) < 120
                        else "任务未完成，请检查服务配置或转人工。"
                    )
                    logging.warning("job %s failed (%s)", j["id"], type(exc).__name__)
                with db() as c:
                    emit(
                        c,
                        s,
                        "assistant",
                        {"message": reply, "status": status},
                        j["chat"],
                    )
                    c.execute("UPDATE job SET state=%s WHERE id=%s", (status, j["id"]))
            else:
                await asyncio.sleep(1)
        except Exception:
            logging.exception("worker iteration failed")
            await asyncio.sleep(3)


@asynccontextmanager
async def lifespan(app):
    async with AsyncPostgresSaver.from_conn_string(dsn()) as saver:
        await saver.setup()
    task = asyncio.create_task(loop())
    yield
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


app = FastAPI(lifespan=lifespan)


@app.get("/health")
def health():
    return {
        "service": "aftercare-agent",
        "model_configured": all(
            os.getenv(k) for k in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
        ),
    }
