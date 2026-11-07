import asyncio
from contextlib import contextmanager

import httpx
import pytest

from aftercare import agent
from aftercare.db import db


@pytest.mark.mock_provider
def test_429_blocks_the_next_request_without_another_reservation(monkeypatch):
    # Use isolated temporary tables on a single connection. Never alter the project ledger.
    with db() as isolated:
        isolated.execute(
            "CREATE TEMP TABLE model_budget (LIKE public.model_budget INCLUDING ALL)"
        )
        isolated.execute(
            "CREATE TEMP TABLE usage_attempt (id bigint GENERATED ALWAYS AS IDENTITY,task text,model text,tokens int,outcome text,http_status int,limit_type text)"
        )

        @contextmanager
        def temporary_db():
            with isolated.transaction():
                yield isolated

        calls = []

        def limited(req):
            calls.append(req.url.path)
            return httpx.Response(429, headers={"Retry-After": "180"})

        client = httpx.AsyncClient
        monkeypatch.setattr(agent, "db", temporary_db)
        monkeypatch.setattr(
            agent.httpx,
            "AsyncClient",
            lambda **kw: client(transport=httpx.MockTransport(limited), **kw),
        )
        for key, value in {
            "LLM_BASE_URL": "https://test.invalid/v1",
            "LLM_MODEL": "test",
            "LLM_API_KEY": "local-test",
        }.items():
            monkeypatch.setenv(key, value)
        for _ in range(2):
            with pytest.raises(agent.ModelRateLimited):
                asyncio.run(
                    agent.completion([{"role": "user", "content": "test"}], None)
                )
        assert calls == ["/v1/chat/completions"]
        assert isolated.execute(
            "SELECT attempts,retry_at>now()+interval '2 minutes' AS cooling FROM model_budget"
        ).fetchone() == {"attempts": 1, "cooling": True}
        assert isolated.execute("SELECT outcome FROM usage_attempt").fetchall() == [
            {"outcome": "RATE_LIMITED"}
        ]
