"""Authored synthetic catalogue labels; not manufacturer specifications."""

import hashlib
import json
from .config import ROOT
from .dataset import connect

PALETTE = [
    ("颜色", ["曜石黑", "雾银灰", "云雾白"]),
    ("颜色", ["森林绿", "奶油白", "岩石灰"]),
    ("颜色", ["炭黑", "岩灰", "雾白"]),
    ("颜色", ["曜石黑", "奶油白", "暖沙色"]),
    ("颜色", ["墨蓝", "浅灰", "军绿"]),
    ("颜色", ["标准黑", "浅灰", "奶白"]),
    ("颜色", ["经典白", "曜石黑", "雾灰"]),
    ("内页", ["横线内页", "方格内页", "空白内页"]),
    ("颜色", ["深蓝", "黑色", "浅卡其"]),
    ("颜色", ["石墨黑", "银灰", "白色"]),
    ("颜色", ["米白", "浅灰", "透明"]),
    ("颜色", ["暖灰", "米白", "棕色"]),
]


def attributes(family, variant):
    key, values = PALETTE[family % len(PALETTE)]
    return json.dumps([{"key": key, "value": values[variant % 3]}], ensure_ascii=False)


def backfill():
    changed = 0
    with connect() as c, c.cursor() as q:
        q.execute("""SELECT s.id,s.sku_code,s.sp_data,p.id FROM pms_sku_stock s
                     JOIN pms_product p ON p.id=s.product_id WHERE p.brand_id=83099
                     AND (p.product_sn LIKE 'AC-PROD-%' OR p.product_sn LIKE 'SC1-P-%') ORDER BY s.id""")
        records = q.fetchall()
        for sid, code, existing, pid in records:
            if existing not in (None, "", "[]"):
                continue
            if code.startswith("AC-SKU-") and 83000 <= pid < 83012:
                n = int(code[7:])
                family = pid - 83000
                variant = n % 2
            elif code.startswith("SC1-S-") and 4000000 <= pid < 4010000:
                n = int(code[6:])
                family = (pid - 4000000) % 12
                variant = n % 3
            else:
                continue
            q.execute(
                "UPDATE pms_sku_stock SET sp_data=%s WHERE id=%s AND (sp_data IS NULL OR sp_data='' OR sp_data='[]')",
                (attributes(family, variant), sid),
            )
            changed += q.rowcount
        c.commit()
        q.execute(
            "SELECT count(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='pms_sku_stock' AND index_name='ac_sku_code'"
        )
        if not q.fetchone()[0]:
            q.execute("ALTER TABLE pms_sku_stock ADD INDEX ac_sku_code(sku_code)")
        q.execute("""SELECT s.id,s.sku_code,s.sp_data FROM pms_sku_stock s JOIN pms_product p ON p.id=s.product_id
                     WHERE p.brand_id=83099 AND (p.product_sn LIKE 'AC-PROD-%' OR p.product_sn LIKE 'SC1-P-%') ORDER BY s.id""")
        rows = q.fetchall()
    manifest = {
        "version": "catalog-attributes-v1",
        "synthetic": True,
        "rows": len(rows),
        "populated": sum(bool(r[2]) for r in rows),
        "content_sha256": hashlib.sha256(
            json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode()
        ).hexdigest(),
        "source": "aftercare/catalog_attributes.py",
        "meaning": "authored display labels only; inventory, prices and historical order attributes unchanged",
        "palette_sha256": hashlib.sha256(
            json.dumps(PALETTE, ensure_ascii=False).encode()
        ).hexdigest(),
    }
    (ROOT / "data/manifests/catalog-attributes-v1.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2)
    )
    return {"changed": changed, **manifest}


if __name__ == "__main__":
    print(json.dumps(backfill(), ensure_ascii=False, indent=2))
