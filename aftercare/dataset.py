"""Deterministic synthetic merchant data. Only seed a dedicated aftercare_mall schema."""

import hashlib
import json
import random
from datetime import datetime, timedelta
from decimal import Decimal

import pymysql

from .config import ROOT, required

CONFIG = ROOT / "data/scenarios/demo.json"
NAMES = [
    "无线耳机",
    "保温杯",
    "便携音箱",
    "台灯",
    "书包",
    "机械键盘",
    "充电器",
    "笔记本",
    "雨伞",
    "鼠标",
    "收纳盒",
    "毛毯",
]


def rows():
    cfg = json.loads(CONFIG.read_text())
    clock = datetime.fromisoformat(cfg["clock"]).replace(tzinfo=None)
    rng = random.Random(cfg["seed"])
    for member in range(1, cfg["members"] + 1):
        for n in range(cfg["orders_per_member"]):
            order = 900000 + member * 100 + n
            date = clock - timedelta(days=1 + n % 12)
            lines = []
            for k in range(2 if n % 3 == 0 else 1):
                sku = (n * 2 + k + member - 1) % 24 if n > 1 else k
                quantity = rng.randint(1, 3)
                lines.append(
                    dict(
                        id=order * 10 + k,
                        sku=sku,
                        title=NAMES[sku // 2],
                        quantity=quantity,
                        cents=4900 + 100 * sku,
                    )
                )
            yield dict(
                id=order,
                member=81000 + member,
                number=f"AC{order}",
                date=date.isoformat(" "),
                status=3 if n < 14 else n % 6,
                items=lines,
            )


def connect():
    return pymysql.connect(
        host="127.0.0.1",
        port=13386,
        user="aftercare",
        password=required("MYSQL_APP_PASSWORD"),
        database="aftercare_mall",
        charset="utf8mb4",
    )


def install_merchant_schema(cursor):
    for name in ("merchant-catalog.sql", "merchant-returns.sql", "merchant-pickup.sql"):
        cursor.execute((ROOT / "integrations/mall" / name).read_text())


def seed_mall():
    with connect() as c, c.cursor() as q:
        install_merchant_schema(q)
        for i in range(1, 7):
            q.execute(
                "INSERT INTO ums_member(id,username,status) VALUES(%s,%s,1) ON DUPLICATE KEY UPDATE id=id",
                (81000 + i, f"aftercare_demo{i}"),
            )
        q.execute(
            "INSERT INTO pms_brand(id,name,show_status) VALUES(83099,'拾物',1) ON DUPLICATE KEY UPDATE id=id"
        )
        categories = ["数码配件", "日常随行", "居家用品"]
        groups = [0, 1, 0, 2, 1, 0, 0, 1, 1, 0, 2, 2]
        for i, name in enumerate(categories):
            q.execute(
                "INSERT INTO pms_product_category(id,name,parent_id,level,show_status) VALUES(%s,%s,0,0,1) ON DUPLICATE KEY UPDATE id=id",
                (83100 + i, name),
            )
        for n, title in enumerate(NAMES):
            q.execute(
                "INSERT INTO pms_product(id,name,product_sn,publish_status) VALUES(%s,%s,%s,1) ON DUPLICATE KEY UPDATE id=id",
                (83000 + n, title, f"AC-PROD-{n:02}"),
            )
            # Backfill display fields on earlier AC seeds as well as fresh installations.
            group = groups[n]
            q.execute(
                """UPDATE pms_product SET brand_id=83099,brand_name='拾物',delete_status=0,
                      product_category_id=%s,product_category_name=%s,product_attribute_category_id=0,
                      promotion_type=0,price=%s WHERE id=%s AND product_sn=%s""",
                (
                    83100 + group,
                    categories[group],
                    50 + 2 * n,
                    83000 + n,
                    f"AC-PROD-{n:02}",
                ),
            )
        for s in range(24):
            q.execute(
                "INSERT INTO pms_sku_stock(id,product_id,sku_code,price,stock) VALUES(%s,%s,%s,%s,100) ON DUPLICATE KEY UPDATE id=id",
                (
                    82000 + s,
                    83000 + s // 2,
                    f"AC-SKU-{s:02}",
                    Decimal(5000 + 100 * s) / 100,
                ),
            )
        from .catalog_attributes import attributes

        for s in range(24):
            q.execute(
                "UPDATE pms_sku_stock SET sp_data=%s WHERE id=%s AND (sp_data IS NULL OR sp_data='' OR sp_data='[]')",
                (attributes(s // 2, s % 2), 82000 + s),
            )
        from .public_catalog import install_demo_offers

        install_demo_offers(q)
        for o in rows():
            q.execute(
                "INSERT INTO oms_order(id,member_id,member_username,receiver_name,receiver_phone,order_sn,status,confirm_status,delete_status,create_time,receive_time) VALUES(%s,%s,%s,'演示收件人','00000000000',%s,%s,%s,0,%s,%s) ON DUPLICATE KEY UPDATE id=id",
                (
                    o["id"],
                    o["member"],
                    f"aftercare_demo{o['member'] - 81000}",
                    o["number"],
                    o["status"],
                    int(o["status"] == 3),
                    o["date"],
                    o["date"],
                ),
            )
            for i in o["items"]:
                price = Decimal(i["cents"]) / 100
                q.execute(
                    "INSERT INTO oms_order_item(id,order_id,order_sn,product_id,product_name,product_sku_id,product_sku_code,product_quantity,product_price,promotion_amount,coupon_amount,integration_amount,real_amount) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,1,0,0,%s) ON DUPLICATE KEY UPDATE id=id",
                    (
                        i["id"],
                        o["id"],
                        o["number"],
                        83000 + i["sku"] // 2,
                        i["title"],
                        82000 + i["sku"],
                        f"AC-SKU-{i['sku']:02}",
                        i["quantity"],
                        price + 1,
                        price,
                    ),
                )
        for member in range(1, 7):
            for offset, status in [(4, 0), (5, 1), (6, 2), (7, 3), (8, 0)]:
                order = 900000 + member * 100 + offset
                app = 700000 + member * 10 + offset
                q.execute(
                    """INSERT INTO oms_order_return_apply(id,order_id,order_sn,product_id,product_name,product_count,return_amount,status,create_time,member_username)
                    SELECT %s,o.id,o.order_sn,i.product_id,i.product_name,i.product_quantity,i.real_amount*i.product_quantity,%s,o.receive_time,o.member_username
                    FROM oms_order o JOIN oms_order_item i ON i.id=o.id*10 WHERE o.id=%s ON DUPLICATE KEY UPDATE id=oms_order_return_apply.id""",
                    (app, status, order),
                )
                if offset != 8:
                    q.execute(
                        "INSERT INTO ai_return_item_link SELECT id,%s,product_quantity FROM oms_order_item WHERE id=%s ON DUPLICATE KEY UPDATE order_item_id=ai_return_item_link.order_item_id",
                        (app, order * 10),
                    )
        q.execute(
            "SELECT COUNT(*) FROM oms_order_item i JOIN oms_order o ON i.order_id=o.id LEFT JOIN pms_sku_stock s ON s.id=i.product_sku_id LEFT JOIN pms_product p ON p.id=s.product_id LEFT JOIN ums_member m ON m.id=o.member_id WHERE o.order_sn LIKE 'AC%' AND (s.id IS NULL OR p.id IS NULL OR m.id IS NULL OR p.id<>i.product_id OR s.sku_code<>i.product_sku_code)"
        )
        if q.fetchone()[0]:
            raise ValueError("种子业务关系校验失败")
        manifest = {}
        for name, query in {
            "seed_claims": "SELECT id,order_id,product_id,product_count,return_amount,status FROM oms_order_return_apply WHERE id BETWEEN 700014 AND 700068 AND id % 10 BETWEEN 4 AND 8 AND order_sn LIKE 'AC%' ORDER BY id",
            "members": "SELECT id,username,status FROM ums_member WHERE id BETWEEN 81001 AND 81006 ORDER BY id",
            "sku": "SELECT id,product_id,sku_code,price FROM pms_sku_stock WHERE id BETWEEN 82000 AND 82023 ORDER BY id",
            "orders": "SELECT id,member_id,order_sn,status,receive_time FROM oms_order WHERE order_sn LIKE 'AC%' ORDER BY id",
            "items": "SELECT i.id,i.order_id,i.product_sku_code,i.product_quantity,i.real_amount FROM oms_order_item i JOIN oms_order o ON i.order_id=o.id WHERE o.order_sn LIKE 'AC%' ORDER BY i.id",
        }.items():
            q.execute(query)
            records = q.fetchall()
            manifest[name] = {
                "count": len(records),
                "sha256": hashlib.sha256(
                    json.dumps(records, default=str, ensure_ascii=False).encode()
                ).hexdigest(),
            }
        if [v["count"] for v in manifest.values()] != [30, 6, 24, 120, 162]:
            raise ValueError(manifest)
        manifest["scenario_sha256"] = hashlib.sha256(CONFIG.read_bytes()).hexdigest()
        path = ROOT / "data/manifests/demo.json"
        path.parent.mkdir(exist_ok=True)
        if path.exists() and json.loads(path.read_text()) != manifest:
            raise ValueError("种子数据与已提交的规范化指纹不一致，请检查差异")
        c.commit()
        if not path.exists():
            path.write_text(json.dumps(manifest, indent=2) + "\n")
        return manifest
