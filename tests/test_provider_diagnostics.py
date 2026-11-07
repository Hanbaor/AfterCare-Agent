import asyncio
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from uuid import uuid4
import httpx
import pytest
from aftercare import agent, failures, model_status
from aftercare.db import db
from conftest import signed, ORIGIN


@pytest.mark.mock_provider
def test_provider_metric_cooldown_and_local_queue_are_distinct(monkeypatch):
    with db() as c:
        c.execute(
            "CREATE TEMP TABLE model_budget (LIKE public.model_budget INCLUDING ALL)"
        )
        c.execute(
            "CREATE TEMP TABLE usage_attempt (LIKE public.usage_attempt INCLUDING ALL)"
        )

        @contextmanager
        def local_db():
            with c.transaction():
                yield c

        monkeypatch.setattr(agent, "db", local_db)
        monkeypatch.setattr(model_status, "db", local_db)
        calls = []

        def limited(request):
            calls.append(1)
            return httpx.Response(
                429,
                json={"message": "TPM limit reached, private-data"},
                headers={"Retry-After": "120"},
            )

        original = httpx.AsyncClient
        monkeypatch.setattr(
            agent.httpx,
            "AsyncClient",
            lambda **kw: original(transport=httpx.MockTransport(limited), **kw),
        )
        for key, value in {
            "LLM_BASE_URL": "https://test.invalid/v1",
            "LLM_API_KEY": "local-test",
            "LLM_MODEL": "test",
            "MODEL_MIN_INTERVAL": "8",
        }.items():
            monkeypatch.setenv(key, value)
        with pytest.raises(agent.ModelRateLimited) as first:
            asyncio.run(agent.completion([{"role": "user", "content": "test"}], None))
        assert first.value.source == "provider" and first.value.limit_type == "TPM"
        assert first.value.retry_at
        assert model_status.status()["state"] == "COOLDOWN"
        before = c.execute(
            "SELECT attempts,tokens,next_call_at FROM model_budget"
        ).fetchone()
        with pytest.raises(agent.ModelRateLimited) as second:
            asyncio.run(agent.completion([{"role": "user", "content": "test"}], None))
        assert second.value.source == "provider_cooldown"
        assert (
            c.execute(
                "SELECT attempts,tokens,next_call_at FROM model_budget"
            ).fetchone()
            == before
        )
        assert calls == [1]
        record = c.execute(
            "SELECT outcome,http_status,limit_type FROM usage_attempt"
        ).fetchone()
        assert record == {
            "outcome": "RATE_LIMITED",
            "http_status": 429,
            "limit_type": "TPM",
        }
        c.execute(
            "UPDATE model_budget SET retry_at=NULL,next_call_at=now()+interval '2 minutes'"
        )
        with pytest.raises(agent.ModelRateLimited) as queue:
            asyncio.run(agent.completion([{"role": "user", "content": "test"}], None))
        assert queue.value.source == "local_queue" and calls == [1]


def test_status_requires_session_and_exposes_no_budget_or_key():
    with httpx.Client(base_url=ORIGIN, trust_env=False) as anonymous:
        assert anonymous.get("/api/model-status").status_code == 401
    with signed("demo6", "mall") as user:
        r = user.get("/api/model-status").raise_for_status().json()
        assert set(r) == {"state", "retry_at"}


def test_failure_reports_source_deadline_without_exception_text():
    job, chat = uuid4(), uuid4()
    with db() as c:
        c.execute(
            "INSERT INTO chat(id,owner,shop,title,external_driver) VALUES(%s,'demo6','mall','QA failure source',true)",
            (chat,),
        )
        c.execute(
            "INSERT INTO job(id,chat,input,state) VALUES(%s,%s,'test','DONE')",
            (job, chat),
        )
    until = datetime.now(timezone.utc) + timedelta(seconds=60)
    for source, code in [
        ("provider", "MODEL_RATE_LIMIT"),
        ("provider_cooldown", "MODEL_RATE_LIMIT"),
        ("local_queue", "MODEL_QUEUE_BUSY"),
    ]:
        failure = failures.describe(
            agent.ModelRateLimited("private-key", source=source, retry_at=until),
            {"chat": chat, "id": job},
        )
        assert failure["code"] == code and failure["retry_at"] == until.isoformat()
        assert "private-key" not in str(failure)
        assert "选择订单" in failure["message"]
