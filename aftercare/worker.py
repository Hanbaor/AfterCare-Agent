import asyncio
import logging
import os
from contextlib import asynccontextmanager

import secrets
from fastapi import FastAPI, Header, HTTPException
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from . import a2a, agent, merchant_agent, vision
from .failures import describe
from .config import dsn, required
from .db import db, emit, scope


def take_job():
    with db() as c:
        return c.execute("""WITH next AS (SELECT j.id FROM job j WHERE (j.state='READY' OR (j.state='RUNNING' AND j.lease<now()))
            AND NOT EXISTS(SELECT 1 FROM job earlier WHERE earlier.chat=j.chat AND earlier.created<j.created AND earlier.state IN ('RUNNING','READY'))
            ORDER BY j.created FOR UPDATE SKIP LOCKED LIMIT 1)
            UPDATE job SET state='RUNNING',lease=now()+interval '4 minutes' FROM next,chat WHERE job.id=next.id AND chat.id=job.chat
            RETURNING job.*,chat.owner,chat.shop,chat.order_item_ref""").fetchone()


async def loop():
    while True:
        try:
            j = await asyncio.to_thread(take_job)
            if j:
                s = scope(j["owner"], j["shop"])
                try:
                    reply = await agent.run(j)
                    status = "DONE"
                except Exception as exc:
                    status = "FAILED"
                    failure = describe(exc, j)
                    reply = failure["message"]
                    with db() as c:
                        emit(
                            c,
                            s,
                            "failure",
                            {"job_id": str(j["id"]), **failure},
                            j["chat"],
                        )
                    logging.warning(
                        "job %s failed %s (%s)",
                        j["id"],
                        failure["code"],
                        ",".join(failure["exception_types"]),
                    )
                with db() as c:
                    emit(
                        c,
                        s,
                        "assistant",
                        {"message": reply, "status": status, "job_id": str(j["id"])},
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


@app.post("/internal/merchant-copilot")
async def internal_merchant_copilot(
    body: dict,
    x_internal_secret: str = Header(default=""),
):
    from .agent_llm import ModelContextLimit, ModelRateLimited

    expected = required("TOOL_TOKEN_SECRET")
    if not x_internal_secret or not secrets.compare_digest(x_internal_secret, expected):
        raise HTTPException(403, "forbidden")
    try:
        return await merchant_agent.handle_copilot(body)
    except ModelRateLimited as exc:
        raise HTTPException(429, str(exc)) from exc
    except ModelContextLimit as exc:
        raise HTTPException(413, str(exc)) from exc
    except ValueError as exc:
        status = 429 if "预算已用尽" in str(exc) else 400
        raise HTTPException(status, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        logging.exception("merchant copilot failed")
        raise HTTPException(502, f"商家 AI 助手暂时不可用：{type(exc).__name__}") from exc


@app.post("/internal/vision-inspect")
async def internal_vision_inspect(
    body: dict,
    x_internal_secret: str = Header(default=""),
):
    from .agent_llm import ModelContextLimit, ModelRateLimited

    expected = required("TOOL_TOKEN_SECRET")
    if not x_internal_secret or not secrets.compare_digest(x_internal_secret, expected):
        raise HTTPException(403, "forbidden")
    try:
        return await vision.run_vision_inspection(body)
    except ModelRateLimited as exc:
        raise HTTPException(429, str(exc)) from exc
    except ModelContextLimit as exc:
        raise HTTPException(413, str(exc)) from exc
    except ValueError as exc:
        status = 429 if "预算已用尽" in str(exc) else 400
        raise HTTPException(status, str(exc)) from exc
    except Exception as exc:
        logging.exception("vision inspect failed")
        raise HTTPException(502, f"视觉验损暂时不可用：{type(exc).__name__}") from exc


@app.post("/internal/a2a-negotiate")
async def internal_a2a_negotiate(
    body: dict,
    x_internal_secret: str = Header(default=""),
):
    from .agent_llm import ModelContextLimit, ModelRateLimited

    expected = required("TOOL_TOKEN_SECRET")
    if not x_internal_secret or not secrets.compare_digest(x_internal_secret, expected):
        raise HTTPException(403, "forbidden")
    try:
        return await a2a.run_a2a_merchant_agent(body)
    except ModelRateLimited as exc:
        raise HTTPException(429, str(exc)) from exc
    except ModelContextLimit as exc:
        raise HTTPException(413, str(exc)) from exc
    except ValueError as exc:
        status = 429 if "预算已用尽" in str(exc) else 400
        raise HTTPException(status, str(exc)) from exc
    except Exception as exc:
        logging.exception("a2a negotiate failed")
        raise HTTPException(502, f"A2A 商家 Agent 暂时不可用：{type(exc).__name__}") from exc


@app.post("/internal/vision-search")
async def internal_vision_search(
    body: dict,
    x_internal_secret: str = Header(default=""),
):
    from .agent_llm import ModelContextLimit, ModelRateLimited

    expected = required("TOOL_TOKEN_SECRET")
    if not x_internal_secret or not secrets.compare_digest(x_internal_secret, expected):
        raise HTTPException(403, "forbidden")
    try:
        return await vision.run_visual_instrument_search(body)
    except ModelRateLimited as exc:
        raise HTTPException(429, str(exc)) from exc
    except ModelContextLimit as exc:
        raise HTTPException(413, str(exc)) from exc
    except ValueError as exc:
        status = 429 if "预算已用尽" in str(exc) else 400
        raise HTTPException(status, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        logging.exception("vision visual search failed")
        raise HTTPException(502, f"拍照识琴暂时不可用：{type(exc).__name__}") from exc
