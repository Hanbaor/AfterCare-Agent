"""Small retrieval diagnostic, not a calibrated confidence score or a benchmark."""

import json, subprocess
from aftercare.policy import vector, RULES
from aftercare.db import db
from aftercare.config import ROOT

queries = [
    ("退货申请窗口是几天", "after_sales"),
    ("只能退回一部分数量吗", "after_sales"),
    ("两台咖啡机只退一台", "after_sales"),
    ("不同颜色要一起退吗", "after_sales"),
    ("天气怎么样", "unrelated"),
    ("股票现在买哪个好", "unrelated"),
    ("讲一个关于航母的故事", "unrelated"),
    ("你们提供免费冰淇淋吗", "unrelated"),
    ("维修预约怎么更改", "unsupported_service"),
]
rows = []
with db() as c:
    for text, label in queries:
        v = vector("为这个句子生成表示以用于检索相关文章：" + text)
        top = c.execute(
            "SELECT clause,category,1-(embedding <=> %s::vector) similarity FROM policy WHERE shop='mall' AND version=%s ORDER BY embedding <=> %s::vector,clause LIMIT 1",
            (v, RULES["mall"]["version"], v),
        ).fetchone()
        rows.append({"query": text, "authored_label": label, **top})
report = {
    "code": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    "rule": RULES["mall"]["version"],
    "type": "authored diagnostic, semantic lane only, no paid model",
    "rows": rows,
    "limit": "The similarity is not answer confidence. Do not use these nine examples as a held-out accuracy measure.",
}
(ROOT / "artifacts/policy-scope/ranking-diagnostic.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2)
)
print(json.dumps(report, ensure_ascii=False))
