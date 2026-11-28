"""Live integration tests for Policy Explorer, Observability, Action Ledger, and Recovery Lab."""

import httpx
import pytest
from conftest import ORIGIN, signed


def test_policy_explorer_returns_hybrid_rrf_breakdown():
    with httpx.Client(base_url=ORIGIN, timeout=30, trust_env=False) as client:
        r = client.get(
            "/api/policy-explorer",
            params={"q": "无线耳机右边没声音怎么退", "shop": "mall", "limit": 5},
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["shop"] == "mall"
        assert "RRF" in data["fusion"]
        assert data["query_terms"]
        assert data["elapsed_ms"] >= 0
        assert len(data["items"]) >= 1
        top = data["items"][0]
        assert top["clause"]
        assert top["title"]
        ret = top["retrieval"]
        assert ret["final_rank"] == 1
        assert ret["rrf_score"] > 0
        assert ret["lexical_rank"] is not None or ret["vector_rank"] is not None

        # Empty query is rejected by FastAPI validation
        bad = client.get("/api/policy-explorer", params={"q": ""})
        assert bad.status_code == 422


def test_ops_observability_and_lab_enforce_operator_rbac():
    with httpx.Client(base_url=ORIGIN, timeout=30, trust_env=False) as anon:
        assert anon.get("/api/ops/metrics").status_code == 401
        assert anon.get("/api/ops/actions").status_code == 401
        assert anon.post("/api/ops/reconcile").status_code == 401
        assert anon.post("/api/ops/recovery-lab/receipt-loss").status_code == 401

    with signed("demo1", "mall") as cust:
        assert cust.get("/api/ops/metrics").status_code == 403
        assert cust.get("/api/ops/actions").status_code == 403
        assert cust.post("/api/ops/reconcile").status_code == 403
        assert cust.post("/api/ops/recovery-lab/receipt-loss").status_code == 403


def test_ops_metrics_ledger_and_reconcile_endpoints():
    with signed("operator", "mall") as ops:
        m = ops.get("/api/ops/metrics")
        assert m.status_code == 200, m.text
        payload = m.json()
        assert "actions" in payload
        assert "tools" in payload
        assert "context_pruning" in payload
        assert "budget" in payload
        assert payload["system"]["policy_clauses"] > 0
        assert payload["v2_eval"]["full"]["correct"] == 30

        ledger = ops.get("/api/ops/actions", params={"limit": 10})
        assert ledger.status_code == 200, ledger.text
        rows = ledger.json()
        assert isinstance(rows, list)
        if rows:
            first = rows[0]
            assert {"action_ref", "state", "shop", "version", "hash_prefix"} <= set(
                first.keys()
            )

        rec = ops.post("/api/ops/reconcile")
        assert rec.status_code == 200, rec.text
        rec_data = rec.json()
        assert "scanned" in rec_data
        assert isinstance(rec_data["results"], list)


@pytest.mark.parametrize(
    ("scenario", "expected_rows"),
    [
        ("receipt-loss", 1),
        ("tamper-guard", 0),
        ("concurrent-idempotency", 1),
    ],
)
def test_recovery_lab_live_scenarios(scenario, expected_rows):
    with signed("operator", "mall") as ops:
        r = ops.post(f"/api/ops/recovery-lab/{scenario}")
        assert r.status_code == 200, r.text
        result = r.json()
        assert result["scenario"] == scenario
        assert result["passed"] is True, result
        assert result["summary"]["merchant_rows"] == expected_rows
        assert result["summary"]["order_ref"]
        assert len(result["steps"]) >= 2
