"""Authored CC Shop studio essential variant labels."""

import hashlib
import json
from .config import ROOT
from .dataset import connect

PALETTE = [
    ("材质", ["透气炭黑丝绒", "经典曜石黑蛋白皮", "深灰天鹅绒"]),
    ("规格", ["012 常规手感", "011 轻软手感", "010 极轻手感"]),
    ("长度", ["3 米直头/弯头", "5 米双直头", "1.5 米短线"]),
    ("版本", ["胡桃木纹版", "哑光炭黑版", "典雅银灰版"]),
    ("颜色", ["古铜拉丝", "曜石哑黑", "拉丝钛银"]),
    ("颜色", ["原色棉麻", "炭黑帆布", "军绿复古"]),
    ("材质", ["北美胡桃木", "自然白蜡木", "哑光黑合金"]),
    ("规格", ["49% RH 2包入", "49% RH 4包入", "双槽琴箱专用"]),
    ("类型", ["琥珀浅色松香", "经典深色松香", "低尘演奏级"]),
    ("规格", ["5A 经典木锤", "5B 强力木锤", "7A 轻巧爵士"]),
    ("规格", ["双层金属圆网", "U 型弧面防喷", "折叠便携款"]),
    ("容量", ["60ml 随行装", "120ml 工作室装", "护理套装"]),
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
