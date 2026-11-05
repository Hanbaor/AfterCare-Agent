"""Exercise context binding before reads/writes and revoke only replaced browser sessions."""
import httpx
from conftest import ORIGIN, signed
from test_shopping import guest
from aftercare.db import db, digest

def test_browser_context_is_bound_and_replaced_session_revoked():
    with guest() as a:
        old = a.get("/api/me").json()
        cookie = a.cookies.get("aftercare")
        response = a.post("/api/shopping/experience", json={})
        response.raise_for_status()
        current = a.get("/api/me").json()
        assert old["owner"] != current["owner"]
        assert old["context_tag"] != current["context_tag"]
        with httpx.Client(base_url=ORIGIN, trust_env=False, cookies={"aftercare": cookie}) as stale:
            assert stale.get("/api/me").status_code == 401
        # Current CSRF cannot authorize an action that started in a different identity.
        headers = {"X-CSRF": current["csrf"], "X-AfterCare-Context": old["context_tag"]}
        r = a.post("/api/shopping/cart", headers=headers,
                   json={"sku": "AC-SKU-01", "quantity": 1, "previous": 0})
        assert r.status_code == 409
        assert r.headers["X-AfterCare-Context"] == current["context_tag"]
        assert a.get("/api/shopping/cart").json()["lines"] == []
        assert a.get("/api/shopping/orders", headers=headers).status_code == 409
        correct = {"X-CSRF": current["csrf"], "X-AfterCare-Context": current["context_tag"]}
        r = a.post("/api/shopping/cart", headers=correct,
                   json={"sku": "AC-SKU-01", "quantity": 1, "previous": 0})
        assert r.status_code == 200
        assert r.headers["Cache-Control"] == "no-store"
        with db() as c:
            c.execute("UPDATE session SET expires=now()-interval '1 second' WHERE digest=%s",
                      (digest(a.cookies.get("aftercare")),))
        assert a.get("/api/me", headers=correct).status_code == 401

def test_relogin_does_not_revoke_other_browser_session():
    with signed("demo6", "mall") as one, signed("demo6", "mall") as two:
        first, second = one.get("/api/me").json(), two.get("/api/me").json()
        assert first["context_tag"] != second["context_tag"]
        one.post("/api/logout", json={}).raise_for_status()
        assert one.get("/api/me").status_code == 401
        assert two.get("/api/me").json()["context_tag"] == second["context_tag"]
