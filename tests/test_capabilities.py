from fastapi.testclient import TestClient
from aftercare.commerce import Shop
from aftercare.db import scope
from aftercare.reference import app


def test_tracking_only_reference_preserves_order_reads(monkeypatch):
    monkeypatch.setenv("REFERENCE_RETURNS_ENABLED", "false")
    shop = Shop(scope("demo1", "reference"))
    with TestClient(app, headers=shop.headers) as api:
        assert api.get("/features").json() == {
            "can_claim": False,
            "can_track": True,
            "line_mode": "entire",
        }
        assert api.get("/purchases").json()
        r = api.get("/lines/L-9001000/assessment")
        assert r.json()["error"] == "UNSUPPORTED_CAPABILITY"
