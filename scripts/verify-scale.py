"""Read-only scale checks against the running WSL application, with measured HTTP timings."""

import json
import statistics
import subprocess
import time
from pathlib import Path
import httpx
from aftercare.config import ROOT
from aftercare.db import db

with httpx.Client(
    base_url="http://localhost:8780", trust_env=False, timeout=20
) as client:
    samples = []

    def measure(path, params=None):
        start = time.perf_counter()
        result = client.get(path, params=params).raise_for_status().json()
        samples.append(
            {
                "path": path,
                "params": params,
                "milliseconds": round((time.perf_counter() - start) * 1000, 2),
            }
        )
        return result

    first = measure("/api/catalog/browse", {"page": 1})
    assert first["total"] == 10012 and len(first["items"]) == 24
    second = measure("/api/catalog/browse", {"page": 2})
    assert not {p["id"] for p in first["items"]} & {p["id"] for p in second["items"]}
    last = measure("/api/catalog/browse", {"page": 418})
    assert len(last["items"]) == 4
    for category in ["数码配件", "日常随行", "居家用品"]:
        rows = measure("/api/catalog/browse", {"category": category})
        assert rows["total"] > 2000 and all(
            p["category"] == category for p in rows["items"]
        )
    found = measure("/api/catalog/browse", {"keyword": "漫游系列"})
    assert found["total"] > 100 and all("漫游系列" in p["name"] for p in found["items"])
    cheap = measure("/api/catalog/browse", {"sort": "low"})["items"]
    assert [p["price_cents"] for p in cheap] == sorted(p["price_cents"] for p in cheap)
    product = measure("/api/catalog/" + str(last["items"][-1]["id"]))
    assert len(product["variants"]) == 3
    passwords = json.loads((ROOT / ".runtime/accounts.json").read_text())
    client.post(
        "/api/login",
        json={
            "name": "scale-demo",
            "password": passwords["scale-demo"],
            "shop": "mall",
        },
    ).raise_for_status()
    owned = measure("/api/shopping/orders", {"page": 1})
    assert owned["total"] == 100 and len(owned["items"]) == 10
    later = measure("/api/shopping/orders", {"page": 10})
    assert len(later["items"]) == 10
    assert not {o["order_ref"] for o in owned["items"]} & {
        o["order_ref"] for o in later["items"]
    }
    assert all(o["order_sn"].startswith("SC1-O-") for o in owned["items"])
with db() as c:
    public = c.execute(
        "SELECT count(*) rows,count(distinct invoice) invoices,count(distinct stock_code) products FROM retail_research.uci_transaction"
    ).fetchone()
assert public["rows"] == 541909
report = {
    "code": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    "catalog_total": 10012,
    "owned_demo_orders": owned["total"],
    "public_dataset": public,
    "http_samples": samples,
    "median_ms": statistics.median(s["milliseconds"] for s in samples),
    "max_ms": max(s["milliseconds"] for s in samples),
    "note": "Sequential local HTTP samples; not a concurrent load test.",
}
out = ROOT / ".runtime/scale-verification.json"
out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
print(out.read_text())
