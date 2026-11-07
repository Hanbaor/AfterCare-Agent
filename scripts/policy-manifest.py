"""Read-only policy publication manifest, excluding vector cache and execution timestamps."""

import hashlib, json, subprocess
from aftercare.config import ROOT
from aftercare.db import db
from aftercare.policy import RULES, content_hash, COLUMNS

with db() as c:
    counts = c.execute(
        "SELECT shop,version,count(*) clauses FROM policy GROUP BY shop,version ORDER BY shop,version"
    ).fetchall()
    active = []
    for shop, rule in RULES.items():
        rows = c.execute(
            "SELECT "
            + COLUMNS
            + " FROM policy WHERE shop=%s AND version=%s ORDER BY clause",
            (shop, rule["version"]),
        ).fetchall()
        active.extend(
            {
                "shop": shop,
                "version": rule["version"],
                "clause": r["clause"],
                "category": r["category"],
                "content_hash": content_hash(r),
            }
            for r in rows
        )
files = [
    "data/policies/clauses.json",
    "data/policies/rules.json",
    "data/policies/taxonomy.json",
]
result = {
    "code": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    "synthetic": True,
    "description": "Original demo merchant policy v2. Historical versions retained separately.",
    "files": {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in files},
    "versions": counts,
    "active_rows": len(active),
    "active_content_sha256": hashlib.sha256(
        json.dumps(active, sort_keys=True).encode()
    ).hexdigest(),
    "active_clauses": active,
}
(ROOT / "data/manifests/policy-v2.json").write_text(
    json.dumps(result, ensure_ascii=False, indent=2)
)
print(json.dumps({"active_rows": len(active), "versions": counts}, ensure_ascii=False))
